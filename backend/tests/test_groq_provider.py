"""Groq transport and budget tests; all HTTP traffic is mocked."""
import json

import httpx
import pytest
from pydantic import BaseModel

from core.config import Settings
from core.llm_client import LLMClientError, RequestAttemptBudget, create_structured_client
from providers.base import ProviderRequest, TargetProviderError
from providers.groq_provider import GROQ_URL, GroqTargetProvider
from core.target_config import TargetSettings


class Draft(BaseModel):
    value: int


def install(monkeypatch, response):
    requests = []
    def handler(request):
        requests.append(request)
        return response
    original = httpx.Client
    monkeypatch.setattr("providers.groq_provider.httpx.Client",
                        lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    return requests


def settings():
    return Settings.from_env(environ={"LLM_PROVIDER": "groq", "GROQ_API_KEY": "test-only",
                                      "GROQ_MODEL": "fixture-model"})


@pytest.mark.parametrize("status,category", [(400, "configuration_error"), (401, "authentication_error"),
                                             (429, "rate_limited"), (503, "transient_error")])
def test_http_errors_budget_no_retry(monkeypatch, status, category):
    requests = install(monkeypatch, httpx.Response(status, json={"message": "sensitive provider data"}))
    budget = RequestAttemptBudget(5)
    client = create_structured_client(settings(), attempt_budget=budget)
    with pytest.raises(LLMClientError) as error:
        client.generate_structured("test", Draft)
    assert error.value.error_category == category
    assert error.value.http_status_code == status
    assert "sensitive" not in str(error.value)
    assert len(requests) == budget.attempts_used == 1
    assert str(requests[0].url) == GROQ_URL


@pytest.mark.parametrize("content,finish", [('{"value":"1"}', "stop"), ('{"value":1}', "length"),
                                           ("not-json", "stop")])
def test_structured_response_fail_closed(monkeypatch, content, finish):
    requests = install(monkeypatch, httpx.Response(200, json={"model": "fixture-model",
        "choices": [{"message": {"content": content}, "finish_reason": finish}]}))
    with create_structured_client(settings()) as client:
        with pytest.raises(LLMClientError):
            client.generate_structured("test", Draft)
        with pytest.raises(LLMClientError) as error:
            client.generate_structured("test", Draft)
    assert error.value.budget_exhausted
    assert len(requests) == 1
    assert json.loads(requests[0].content)["response_format"] == {"type": "json_object"}


def test_target_preserves_response_and_reported_identity(monkeypatch):
    requests = install(monkeypatch, httpx.Response(200, json={"model": "actual-fixture-model",
        "choices": [{"message": {"content": " raw answer "}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 3}}))
    provider = GroqTargetProvider(TargetSettings(provider="groq", model="fixture-model", api_key="test-only"))
    budget = RequestAttemptBudget(1)
    request = ProviderRequest("prompt", "fixture-model", .2, 100, 30, 60)
    result = provider.generate(request, attempt_budget=budget, max_attempts=5)
    assert result.text == " raw answer "
    assert result.actual_model_id == "actual-fixture-model"
    assert result.input_tokens == 10
    assert result.finish_reason == "stop"
    with pytest.raises(TargetProviderError):
        provider.generate(request, attempt_budget=budget, max_attempts=5)
    assert len(requests) == 1
    assert json.loads(requests[0].content)["messages"] == [{"role": "user", "content": "prompt"}]


def test_structured_429_retries_respect_retry_after_and_count_each_attempt(monkeypatch):
    replies = [
        httpx.Response(429, json={"message": "rate limited"}),
        httpx.Response(429, headers={"Retry-After": "2"}, json={"message": "rate limited"}),
        httpx.Response(200, json={"model": "fixture-model", "choices": [
            {"message": {"content": '{"value":7}'}, "finish_reason": "stop"}]}),
    ]
    requests = []
    original = httpx.Client

    def handler(request):
        requests.append(request)
        return replies.pop(0)

    monkeypatch.setattr("providers.groq_provider.httpx.Client",
                        lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr("providers.groq_provider.random.uniform", lambda low, high: high)
    waits = []
    budget = RequestAttemptBudget(3)
    client = create_structured_client(settings(), attempt_budget=budget, max_total_attempts=3,
                                      sleep=waits.append)
    result = client.generate_structured("test", Draft)
    assert result.response.value == 7
    assert result.attempt_count == budget.attempts_used == len(requests) == 3
    assert waits == [0.5, 2.0]
