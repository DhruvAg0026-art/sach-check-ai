from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.config import ConfigurationError, Settings
from core.llm_client import LLMClient, RequestAttemptBudget
from core.verification_config import VerificationSettings
from providers.verification_provider import (
    GeminiVerificationProvider,
    VERIFICATION_SYSTEM_INSTRUCTION,
    VerificationProviderError,
)
from providers.verification_registry import create_verification_provider
from schemas.verification import SemanticEvidenceJudgmentBatch


def test_gemini_provider_uses_strict_local_schema_and_no_tools() -> None:
    budget = RequestAttemptBudget(1)
    mock_client = Mock()
    expected = SemanticEvidenceJudgmentBatch()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        parsed=expected.model_dump(),
        text=None,
        model_version="verifier-model-v2",
    )
    configuration = VerificationSettings(
        provider="gemini",
        model="verifier-model",
        gemini_api_key="verification-secret",
        max_attempts_per_claim=1,
    )
    provider = create_verification_provider(
        configuration,
        attempt_budget=budget,
        client=mock_client,
    )

    result = provider.verify(
        payload='{"claim":{"claim_text":"पृथ्वी"},"evidence":[]}',
        attempt_budget=budget,
        max_attempts=1,
    )

    call = mock_client.models.generate_content.call_args.kwargs
    assert call["model"] == "verifier-model"
    assert call["config"].tools is None
    assert call["config"].system_instruction == VERIFICATION_SYSTEM_INSTRUCTION
    assert call["config"].response_schema["properties"]["judgments"]
    assert result.actual_model_id == "verifier-model-v2"
    assert result.api_attempt_count == budget.attempts_used == 1
    assert result.fallback_used is False
    assert "verification-secret" not in call["contents"]


def test_verifier_model_is_independent_and_credentials_are_hidden() -> None:
    with pytest.raises(ConfigurationError, match="VERIFIER_MODEL is required"):
        VerificationSettings.from_env(
            {
                "VERIFIER_PROVIDER": "gemini",
                "GEMINI_MODEL": "attacker-model",
                "GEMINI_API_KEY": "shared-key",
            }
        )

    settings = VerificationSettings.from_env(
        {
            "VERIFIER_PROVIDER": "gemini",
            "VERIFIER_MODEL": "verifier-only",
            "GEMINI_MODEL": "attacker-model",
            "GEMINI_API_KEY": "shared-key",
        }
    )
    assert settings.model == "verifier-only"
    assert settings.gemini_api_key == "shared-key"
    assert "shared-key" not in repr(settings)


def test_verifier_key_override_and_attempt_configuration_are_bounded() -> None:
    settings = VerificationSettings.from_env(
        {
            "VERIFIER_PROVIDER": "gemini",
            "VERIFIER_MODEL": "verifier-model",
            "VERIFIER_GEMINI_API_KEY": "separate-key",
            "GEMINI_API_KEY": "shared-key",
            "VERIFIER_MAX_ATTEMPTS_PER_CLAIM": "1",
            "VERIFIER_MAX_EVIDENCE_PER_CLAIM": "3",
        }
    )
    assert settings.gemini_api_key == "separate-key"
    assert settings.max_attempts_per_claim == 1
    assert settings.max_evidence_per_claim == 3
    with pytest.raises(ConfigurationError, match="from 1 to 5"):
        VerificationSettings.from_env(
            {
                "VERIFIER_PROVIDER": "mock",
                "VERIFIER_MAX_ATTEMPTS_PER_CLAIM": "6",
            }
        )


def test_gemini_verification_stops_at_shared_budget_without_fallback() -> None:
    budget = RequestAttemptBudget(1)
    mock_client = Mock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        parsed=SemanticEvidenceJudgmentBatch().model_dump(),
        text=None,
        model_version="verifier-model",
    )
    llm_client = LLMClient(
        Settings(
            gemini_api_key="test-key",
            gemini_model="verifier-model",
            gemini_fallback_model="must-not-be-used",
        ),
        client=mock_client,
        max_total_attempts=2,
        max_primary_attempts=1,
        attempt_budget=budget,
        base_delay_seconds=0,
        max_delay_seconds=0,
    )
    provider = GeminiVerificationProvider(
        llm_client,
        requested_model_id="verifier-model",
    )
    provider.verify(
        payload='{"evidence":[]}',
        attempt_budget=budget,
        max_attempts=1,
    )

    with pytest.raises(VerificationProviderError) as error:
        provider.verify(
            payload='{"evidence":[]}',
            attempt_budget=budget,
            max_attempts=1,
        )

    assert error.value.category == "attempt_budget_exhausted"
    assert budget.attempts_used == 1
    assert mock_client.models.generate_content.call_count == 1
