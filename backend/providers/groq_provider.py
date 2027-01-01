"""Bounded Groq chat-completions transport, without automatic retry or fallback."""
from dataclasses import dataclass
from time import monotonic
import json

import httpx
from pydantic import ValidationError

from core.llm_client import GenerationResult, LLMClientError, RequestAttemptBudget
from providers.base import ProviderRequest, ProviderResponse, TargetProvider, TargetProviderError
from schemas.prompt import RequestDiagnostic
from schemas.target import TargetRequestDiagnostic

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


@dataclass(frozen=True)
class GroqFailure(Exception):
    category: str
    status: int | None = None


def post_chat(key, body, timeout):
    # No redirect, retry, tools or alternate endpoint. Never log headers/body.
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            res = client.post(GROQ_URL, headers={"Authorization": f"Bearer {key}"}, json=body)
        if res.status_code != 200:
            category = {400: "configuration_error", 401: "authentication_error",
                        403: "permission_denied", 404: "configuration_error",
                        429: "rate_limited"}.get(res.status_code,
                        "transient_error" if res.status_code >= 500 else "permanent_api_error")
            raise GroqFailure(category, res.status_code)
        payload = res.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("choices"), list) or len(payload["choices"]) != 1:
            raise ValueError("Invalid response envelope")
        choice = payload["choices"][0]
        if not isinstance(choice, dict):
            raise ValueError("Invalid choice")
        message = choice["message"]
        if not isinstance(message, dict):
            raise ValueError("Invalid message")
        return payload, choice, message
    except httpx.TimeoutException:
        raise GroqFailure("timeout") from None
    except httpx.HTTPError:
        raise GroqFailure("transient_error") from None
    except (ValueError, TypeError, KeyError):
        raise GroqFailure("invalid_response") from None


def actual_model(payload):
    value = payload.get("model")
    return value if isinstance(value, str) and value.strip() else None


def token_count(usage, key):
    value = usage.get(key) if isinstance(usage, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


class GroqTargetProvider(TargetProvider):
    name = "groq"

    def __init__(self, settings):
        self.settings = settings

    def generate(self, request: ProviderRequest, *, attempt_budget, max_attempts, reserve_attempts=0):
        if max_attempts < 1 or attempt_budget.remaining <= reserve_attempts or not attempt_budget.consume():
            raise TargetProviderError("attempt_budget_exhausted", attempt_count=0)
        start = monotonic()
        try:
            payload, choice, message = post_chat(self.settings.api_key, {
                "model": request.model_id,
                "messages": [{"role": "user", "content": request.prompt}],
                "temperature": request.temperature,
                "max_completion_tokens": request.max_output_tokens,
            }, min(request.timeout_seconds, request.total_timeout_seconds))
        except GroqFailure as exc:
            d = TargetRequestDiagnostic(requested_model_id=request.model_id, attempt_number=1,
                request_latency_seconds=monotonic()-start, http_status_code=exc.status, error_category=exc.category)
            raise TargetProviderError(exc.category, attempt_count=1, diagnostics=[d]) from None
        reason = choice.get("finish_reason")
        text = message.get("content")
        blocked = reason == "content_filter" or bool(message.get("refusal"))
        if message.get("tool_calls"):
            reason = "UNEXPECTED_TOOL_CALL"
        usage = payload.get("usage", {})
        return ProviderResponse(text=text if isinstance(text, str) else None,
            actual_model_id=actual_model(payload), attempt_count=1,
            input_tokens=token_count(usage, "prompt_tokens"), output_tokens=token_count(usage, "completion_tokens"),
            finish_reason=reason if isinstance(reason, str) else None, blocked=blocked,
            diagnostics=(TargetRequestDiagnostic(requested_model_id=request.model_id, attempt_number=1,
                request_latency_seconds=monotonic()-start, http_status_code=200),))


class GroqStructuredClient:
    """JSON mode + exact local Pydantic validation. Invalid output stays failed."""
    provider_name = "groq"

    def __init__(self, settings, *, attempt_budget=None, max_total_attempts=1, **kwargs):
        self.settings = settings
        self.attempt_budget = attempt_budget or RequestAttemptBudget(max_total_attempts)
        self.actual_model_id = self.reported_model = self.raw_text = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        pass

    def generate_structured(self, contents, response_schema, *, system_instruction=None,
                            max_attempts=None, provider_schema=None, max_output_tokens=None):
        self.actual_model_id = self.reported_model = self.raw_text = None
        if not contents.strip():
            raise ValueError("Empty structured request")
        if max_attempts is not None and max_attempts < 1:
            raise ValueError("Positive attempt cap required")
        if not self.attempt_budget.consume():
            raise LLMClientError("Groq attempt budget exhausted.", error_category="attempt_budget_exhausted",
                                 budget_exhausted=True)
        start = monotonic()
        model = self.settings.groq_model
        # Use the *local* response schema (including definitions), not the Gemini-specific wire format.
        instruction = (system_instruction or "Follow the requested task.") + (
            "\nReturn exactly one JSON object conforming to this JSON schema. No markdown or extra keys.\n"
            + json.dumps(response_schema.model_json_schema(), ensure_ascii=False, separators=(",", ":")))
        status = None
        try:
            payload, choice, message = post_chat(self.settings.groq_api_key, {
                "model": model,
                "messages": [{"role": "system", "content": instruction},
                             {"role": "user", "content": contents}],
                "response_format": {"type": "json_object"},
                "temperature": 0.2,
                "max_completion_tokens": max_output_tokens or 4096,
            }, min(self.settings.request_timeout_seconds, self.settings.total_timeout_seconds))
            status = 200
            self.actual_model_id = self.reported_model = actual_model(payload)
            self.raw_text = message.get("content") if isinstance(message.get("content"), str) else None
            if (choice.get("finish_reason") != "stop" or not self.raw_text
                    or message.get("tool_calls") or message.get("refusal")):
                raise GroqFailure("incomplete_response", 200)
            parsed = response_schema.model_validate_json(self.raw_text, strict=True)
        except (GroqFailure, ValidationError) as exc:
            category = exc.category if isinstance(exc, GroqFailure) else "invalid_structured_response"
            status = exc.status if isinstance(exc, GroqFailure) else status
            d = RequestDiagnostic(model_id=model, request_duration_seconds=monotonic()-start,
                attempt_number=1, http_status_code=status, fallback_used=False, error_category=category)
            raise LLMClientError("Groq structured request failed.", [d], error_category=category) from None
        elapsed = monotonic()-start
        d = RequestDiagnostic(model_id=model, request_duration_seconds=elapsed, attempt_number=1,
            http_status_code=200, fallback_used=False, error_category=None)
        return GenerationResult(parsed, model, elapsed, 1, False, (d,), self.actual_model_id)
