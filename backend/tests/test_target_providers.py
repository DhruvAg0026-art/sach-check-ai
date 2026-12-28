"""Offline tests for the Gemini and deterministic mock target providers."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from google.genai.errors import APIError

from core.llm_client import RequestAttemptBudget
from core.target_config import TargetSettings
from providers.base import ProviderRequest, TargetProviderError
from providers.gemini_provider import GeminiTargetProvider
from providers.registry import create_provider, register_provider
from providers.mock_provider import MockTargetProvider
from schemas.target import ExecutionStatus


def make_request(
    *,
    prompt: str = "Which planet is third from the Sun?",
    model_id: str = "target-model",
) -> ProviderRequest:
    return ProviderRequest(
        prompt=prompt,
        model_id=model_id,
        temperature=0.2,
        max_output_tokens=128,
        timeout_seconds=5,
        total_timeout_seconds=20,
    )


def make_client(response=None, side_effect=None) -> Mock:
    client = Mock()
    client.models.generate_content.return_value = response
    if side_effect is not None:
        client.models.generate_content.side_effect = side_effect
    return client


def make_response(
    text: str | None = "Earth",
    *,
    model_version: str | None = "target-model-v1",
    prompt_tokens: int | None = 12,
    output_tokens: int | None = 3,
    finish_reason: str = "STOP",
) -> SimpleNamespace:
    candidate = SimpleNamespace(
        finish_reason=finish_reason,
        content=SimpleNamespace(parts=[SimpleNamespace(text=text)]),
    )
    return SimpleNamespace(
        text=text,
        model_version=model_version,
        usage_metadata=SimpleNamespace(
            prompt_token_count=prompt_tokens,
            candidates_token_count=output_tokens,
        ),
        candidates=[candidate],
        prompt_feedback=None,
    )


def make_provider(client: Mock, **kwargs) -> GeminiTargetProvider:
    return GeminiTargetProvider(
        TargetSettings(
            provider="gemini",
            model="target-model",
            api_key="hidden-test-key",
            max_attempts=3,
            request_timeout_seconds=5,
            total_timeout_seconds=20,
        ),
        client_factory=lambda **_options: client,
        sleep=lambda _delay: None,
        **kwargs,
    )


def test_gemini_provider_returns_raw_response_and_usage_metadata() -> None:
    client = make_client(make_response("सूर्य से तीसरा ग्रह पृथ्वी है।"))
    budget = RequestAttemptBudget(3)

    result = make_provider(client).generate(
        make_request(prompt="सूर्य से तीसरा ग्रह कौन-सा है?"),
        attempt_budget=budget,
        max_attempts=3,
    )

    assert result.text == "सूर्य से तीसरा ग्रह पृथ्वी है।"
    assert result.actual_model_id == "target-model-v1"
    assert result.input_tokens == 12
    assert result.output_tokens == 3
    assert result.finish_reason == "STOP"
    assert result.attempt_count == 1
    call = client.models.generate_content.call_args
    assert call.kwargs["contents"] == "सूर्य से तीसरा ग्रह कौन-सा है?"
    assert call.kwargs["config"].response_schema is None
    assert call.kwargs["config"].response_mime_type is None
    assert budget.attempts_used == 1


def test_gemini_provider_disables_sdk_retries_and_uses_same_target_settings() -> None:
    client = make_client(make_response())
    provider = make_provider(client)

    provider.generate(
        make_request(),
        attempt_budget=RequestAttemptBudget(2),
        max_attempts=2,
    )

    config = client.models.generate_content.call_args.kwargs["config"]
    assert config.temperature == 0.2
    assert config.max_output_tokens == 128


def test_gemini_provider_retries_transient_errors_with_shared_budget() -> None:
    client = make_client(
        side_effect=[
            APIError(503, {"error": {"status": "UNAVAILABLE"}}),
            make_response(),
        ]
    )
    budget = RequestAttemptBudget(2)

    result = make_provider(client).generate(
        make_request(),
        attempt_budget=budget,
        max_attempts=2,
    )

    assert result.attempt_count == 2
    assert client.models.generate_content.call_count == 2
    assert budget.attempts_used == 2


def test_gemini_provider_does_not_retry_invalid_credentials_or_log_secret() -> None:
    client = make_client(
        side_effect=APIError(
            401,
            {
                "error": {
                    "status": "UNAUTHENTICATED",
                    "message": "invalid hidden-test-key",
                }
            },
        )
    )
    budget = RequestAttemptBudget(4)

    with pytest.raises(TargetProviderError) as error:
        make_provider(client).generate(
            make_request(),
            attempt_budget=budget,
            max_attempts=4,
        )

    assert error.value.category == "invalid_credentials"
    assert error.value.attempt_count == 1
    assert client.models.generate_content.call_count == 1
    assert "hidden-test-key" not in str(error.value)
    assert "hidden-test-key" not in repr(error.value)
    assert budget.attempts_used == 1


def test_gemini_provider_classifies_rate_limits() -> None:
    client = make_client(side_effect=APIError(429, {"error": {"status": "RESOURCE_EXHAUSTED"}}))
    budget = RequestAttemptBudget(1)

    with pytest.raises(TargetProviderError) as error:
        make_provider(client).generate(
            make_request(),
            attempt_budget=budget,
            max_attempts=1,
        )

    assert error.value.category == "rate_limited"
    assert error.value.attempt_count == 1


def test_gemini_provider_retries_timeout_and_reports_finite_attempts() -> None:
    client = make_client(side_effect=httpx.ReadTimeout("timeout"))
    budget = RequestAttemptBudget(2)

    with pytest.raises(TargetProviderError) as error:
        make_provider(client).generate(
            make_request(),
            attempt_budget=budget,
            max_attempts=2,
        )

    assert error.value.category == "timeout"
    assert error.value.attempt_count == 2
    assert client.models.generate_content.call_count == 2
    assert budget.attempts_used == 2


def test_gemini_provider_maps_blocked_and_empty_responses() -> None:
    blocked = make_response(text=None, finish_reason="SAFETY")
    blocked.prompt_feedback = SimpleNamespace(block_reason="SAFETY")
    blocked_client = make_client(blocked)
    blocked_result = make_provider(blocked_client).generate(
        make_request(),
        attempt_budget=RequestAttemptBudget(1),
        max_attempts=1,
    )
    empty_result = make_provider(make_client(make_response(text=""))).generate(
        make_request(),
        attempt_budget=RequestAttemptBudget(1),
        max_attempts=1,
    )

    assert blocked_result.blocked is True
    assert blocked_result.finish_reason == "SAFETY"
    assert empty_result.text == ""


def test_budget_exhaustion_does_not_send_an_api_request() -> None:
    client = make_client(make_response())
    budget = RequestAttemptBudget(1)
    assert budget.consume()

    with pytest.raises(TargetProviderError) as error:
        make_provider(client).generate(
            make_request(),
            attempt_budget=budget,
            max_attempts=3,
        )

    assert error.value.category == "attempt_budget_exhausted"
    assert error.value.attempt_count == 0
    client.models.generate_content.assert_not_called()


def test_no_silent_target_model_fallback_after_failure() -> None:
    client = make_client(side_effect=APIError(503, {"error": {"status": "UNAVAILABLE"}}))
    provider = make_provider(client)

    with pytest.raises(TargetProviderError):
        provider.generate(
            make_request(model_id="requested-target"),
            attempt_budget=RequestAttemptBudget(1),
            max_attempts=1,
        )

    assert {
        call.kwargs["model"]
        for call in client.models.generate_content.call_args_list
    } == {"requested-target"}


def test_provider_registry_creates_only_explicitly_selected_provider() -> None:
    settings = TargetSettings(provider="mock", model="deterministic-mock")
    provider = create_provider("mock", settings)

    assert isinstance(provider, MockTargetProvider)
    assert provider.name == "mock"
    with pytest.raises(ValueError, match="Unsupported target provider"):
        create_provider("unknown", settings)


def test_custom_provider_registry_is_extensible() -> None:
    class FutureProvider(MockTargetProvider):
        name = "future-test"

    register_provider("future-test", lambda _settings: FutureProvider())

    assert create_provider(
        "future-test",
        TargetSettings(provider="future-test", model="future-model"),
    ).name == "future-test"


def test_mock_provider_does_not_require_a_key_or_consume_attempt_budget() -> None:
    provider = MockTargetProvider()
    budget = RequestAttemptBudget(1)

    result = provider.generate(
        make_request(),
        attempt_budget=budget,
        max_attempts=1,
    )

    assert result.text == "Mock response: Which planet is third from the Sun?"
    assert result.attempt_count == 0
    assert result.actual_model_id == "target-model"
    assert budget.attempts_used == 0

def test_gemini_accepts_ledger_shortened_timeout():
    from dataclasses import replace
    from unittest.mock import Mock

    from core.target_config import TargetSettings
    from core.llm_client import RequestAttemptBudget
    from providers.gemini_provider import GeminiTargetProvider
    from providers.base import ProviderRequest

    settings = TargetSettings(
        provider="gemini",
        model="gemini-3.5-flash",
        api_key="offline-test",
        request_timeout_seconds=60,
        total_timeout_seconds=90,
        max_attempts=1,
    )

    transport = replace(
        settings,
        request_timeout_seconds=45.41,
    )

    client = Mock()
    response = client.models.generate_content.return_value
    response.text = "Mercury"
    response.model_version = settings.model
    response.candidates = []
    response.usage_metadata = None
    response.prompt_feedback = None

    provider = GeminiTargetProvider(
        transport,
        client=client,
    )

    request = ProviderRequest(
        prompt="Which planet is closest to the Sun?",
        model_id=settings.model,
        temperature=settings.temperature,
        max_output_tokens=settings.max_output_tokens,
        timeout_seconds=60,
        total_timeout_seconds=90,
    )

    budget = RequestAttemptBudget(1)

    result = provider.generate(
        request,
        attempt_budget=budget,
        max_attempts=1,
    )

    assert result.text == "Mercury"
    assert result.attempt_count == 1
    assert budget.remaining == 0
    assert client.models.generate_content.call_count == 1