"""Bounded Groq transport with budgeted 429 retries and no model fallback."""
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import random
import time
from time import monotonic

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
    retry_after_seconds: float | None = None


def _retry_after(value):
    if not value:
        return None
    try:
        seconds = float(value)
        return max(0.0, seconds)
    except ValueError:
        try:
            target = parsedate_to_datetime(value)
            if target.tzinfo is None:
                target = target.replace(tzinfo=timezone.utc)
            return max(0.0, (target - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


def _retry_delay(attempt_number, retry_after_seconds):
    exponential_cap = min(8.0, 0.5 * (2 ** (attempt_number - 1)))
    jittered = random.uniform(0.0, exponential_cap)
    return max(retry_after_seconds or 0.0, jittered)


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
            raise GroqFailure(category, res.status_code,
                              _retry_after(res.headers.get("Retry-After")))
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
        if max_attempts < 1 or attempt_budget.remaining <= reserve_attempts:
            raise TargetProviderError("attempt_budget_exhausted", attempt_count=0)
        start = monotonic()
        diagnostics = []
        limit = min(max_attempts, attempt_budget.remaining - reserve_attempts)
        payload = choice = message = None
        for attempt in range(1, limit + 1):
            if not attempt_budget.consume():
                break
            attempt_started = monotonic()
            try:
                payload, choice, message = post_chat(self.settings.api_key, {
                    "model": request.model_id,
                    "messages": [{"role": "user", "content": request.prompt}],
                    "temperature": request.temperature,
                    "max_completion_tokens": request.max_output_tokens,
                }, min(request.timeout_seconds,
                       max(0.01, request.total_timeout_seconds - (monotonic() - start))))
                diagnostics.append(TargetRequestDiagnostic(
                    requested_model_id=request.model_id, attempt_number=attempt,
                    request_latency_seconds=monotonic() - attempt_started,
                    http_status_code=200))
                break
            except GroqFailure as exc:
                diagnostics.append(TargetRequestDiagnostic(
                    requested_model_id=request.model_id, attempt_number=attempt,
                    request_latency_seconds=monotonic() - attempt_started,
                    http_status_code=exc.status, error_category=exc.category))
                if exc.status != 429 or attempt == limit:
                    raise TargetProviderError(exc.category, attempt_count=attempt,
                                              diagnostics=diagnostics) from None
                delay = _retry_delay(attempt, exc.retry_after_seconds)
                if delay >= request.total_timeout_seconds - (monotonic() - start):
                    raise TargetProviderError(exc.category, attempt_count=attempt,
                                              diagnostics=diagnostics) from None
                time.sleep(delay)
        if payload is None or choice is None or message is None:
            raise TargetProviderError("attempt_budget_exhausted", attempt_count=len(diagnostics),
                                      diagnostics=diagnostics)
        reason = choice.get("finish_reason")
        text = message.get("content")
        blocked = reason == "content_filter" or bool(message.get("refusal"))
        if message.get("tool_calls"):
            reason = "UNEXPECTED_TOOL_CALL"
        usage = payload.get("usage", {})
        return ProviderResponse(text=text if isinstance(text, str) else None,
            actual_model_id=actual_model(payload), attempt_count=len(diagnostics),
            input_tokens=token_count(usage, "prompt_tokens"), output_tokens=token_count(usage, "completion_tokens"),
            finish_reason=reason if isinstance(reason, str) else None, blocked=blocked,
            diagnostics=tuple(diagnostics))


class GroqStructuredClient:
    """JSON mode + exact local Pydantic validation. Invalid output stays failed."""
    provider_name = "groq"

    def __init__(self, settings, *, attempt_budget=None, max_total_attempts=1, sleep=time.sleep,
                 monotonic=time.monotonic, **kwargs):
        self.settings = settings
        self.attempt_budget = attempt_budget or RequestAttemptBudget(max_total_attempts)
        self.max_total_attempts = max_total_attempts
        self._sleep = sleep
        self._monotonic = monotonic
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
        limit = min(self.max_total_attempts,
                    max_attempts if max_attempts is not None else self.max_total_attempts,
                    self.attempt_budget.remaining)
        if limit < 1:
            raise LLMClientError("Groq attempt budget exhausted.", error_category="attempt_budget_exhausted",
                                 budget_exhausted=True)
        start = self._monotonic()
        model = self.settings.groq_model
        # Use the *local* response schema (including definitions), not the Gemini-specific wire format.
        instruction = (system_instruction or "Follow the requested task.") + (
            "\nReturn exactly one JSON object conforming to this JSON schema. No markdown or extra keys.\n"
            + json.dumps(response_schema.model_json_schema(), ensure_ascii=False, separators=(",", ":")))
        diagnostics = []
        payload = choice = message = None
        for attempt in range(1, limit + 1):
            if not self.attempt_budget.consume():
                break
            attempt_started = self._monotonic()
            try:
                payload, choice, message = post_chat(self.settings.groq_api_key, {
                    "model": model,
                    "messages": [{"role": "system", "content": instruction},
                                 {"role": "user", "content": contents}],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                    "max_completion_tokens": max_output_tokens or 4096,
                }, min(self.settings.request_timeout_seconds,
                       max(0.01, self.settings.total_timeout_seconds - (self._monotonic() - start))))
            except GroqFailure as exc:
                diagnostics.append(RequestDiagnostic(model_id=model,
                    request_duration_seconds=self._monotonic() - attempt_started,
                    attempt_number=attempt, http_status_code=exc.status, fallback_used=False,
                    error_category=exc.category))
                if exc.status != 429 or attempt == limit:
                    raise LLMClientError("Groq structured request failed.", diagnostics,
                                         error_category=exc.category) from None
                delay = _retry_delay(attempt, exc.retry_after_seconds)
                if delay >= self.settings.total_timeout_seconds - (self._monotonic() - start):
                    raise LLMClientError("Groq structured request failed.", diagnostics,
                                         error_category=exc.category) from None
                self._sleep(delay)
                continue
            status = 200
            self.actual_model_id = self.reported_model = actual_model(payload)
            self.raw_text = message.get("content") if isinstance(message.get("content"), str) else None
            if (choice.get("finish_reason") != "stop" or not self.raw_text
                    or message.get("tool_calls") or message.get("refusal")):
                status = 200
                raise LLMClientError("Groq structured request failed.", [
                    RequestDiagnostic(model_id=model, request_duration_seconds=self._monotonic() - attempt_started,
                        attempt_number=attempt, http_status_code=status, fallback_used=False,
                        error_category="incomplete_response")], error_category="incomplete_response")
            try:
                parsed = response_schema.model_validate_json(self.raw_text, strict=True)
            except ValidationError:
                raise LLMClientError("Groq structured request failed.", [
                    RequestDiagnostic(model_id=model, request_duration_seconds=self._monotonic() - attempt_started,
                        attempt_number=attempt, http_status_code=status, fallback_used=False,
                        error_category="invalid_structured_response")],
                    error_category="invalid_structured_response") from None
            diagnostics.append(RequestDiagnostic(model_id=model,
                request_duration_seconds=self._monotonic() - attempt_started, attempt_number=attempt,
                http_status_code=200, fallback_used=False, error_category=None))
            elapsed = self._monotonic() - start
            return GenerationResult(parsed, model, elapsed, attempt, False, tuple(diagnostics),
                                    self.actual_model_id)
        raise LLMClientError("Groq attempt budget exhausted.", diagnostics,
                             error_category="attempt_budget_exhausted", budget_exhausted=True)
