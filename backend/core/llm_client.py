"""Reusable structured-output client for the Google GenAI SDK."""

from __future__ import annotations

import json
import logging
import math
import random
import re
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Generic, Protocol, TypeVar

from google import genai
from google.genai import errors, types
from httpx import ConnectError as HTTPXConnectError
from httpx import TimeoutException as HTTPXTimeoutException
from httpx2 import ConnectError as HTTPX2ConnectError
from httpx2 import TimeoutException as HTTPX2TimeoutException
from pydantic import BaseModel, ValidationError

from core.config import Settings
from schemas.prompt import RequestDiagnostic

LOGGER = logging.getLogger(__name__)
TRANSIENT_STATUS_CODES = frozenset({429, 500, 503, 504})
TRANSIENT_TRANSPORT_ERRORS = (
    HTTPXConnectError,
    HTTPXTimeoutException,
    HTTPX2ConnectError,
    HTTPX2TimeoutException,
)

ResponseT = TypeVar("ResponseT", bound=BaseModel)


@dataclass(frozen=True)
class GenerationResult(Generic[ResponseT]):
    """Structured response and safe generation metadata."""

    response: ResponseT
    model_id: str
    request_duration_seconds: float
    attempt_count: int
    fallback_used: bool
    diagnostics: tuple[RequestDiagnostic, ...]
    actual_model_id: str | None = None


class RequestAttemptBudget:
    """Thread-safe ceiling shared by generation and semantic API requests."""

    def __init__(self, max_attempts: int) -> None:
        if (
            not isinstance(max_attempts, int)
            or isinstance(max_attempts, bool)
            or max_attempts < 1
        ):
            raise ValueError("max_attempts must be a positive integer.")
        self.max_attempts = max_attempts
        self._attempts_used = 0
        self._lock = threading.Lock()

    @property
    def attempts_used(self) -> int:
        with self._lock:
            return self._attempts_used

    @property
    def remaining(self) -> int:
        with self._lock:
            return self.max_attempts - self._attempts_used

    def consume(self) -> bool:
        """Reserve one API attempt, returning false once the cap is reached."""
        with self._lock:
            if self._attempts_used >= self.max_attempts:
                return False
            self._attempts_used += 1
            return True


class LLMClientError(RuntimeError):
    """Raised when Gemini cannot return a valid structured response."""

    def __init__(
        self,
        message: str,
        diagnostics: Sequence[RequestDiagnostic] = (),
        *,
        error_category: str | None = None,
        budget_exhausted: bool = False,
    ) -> None:
        super().__init__(message)
        self.diagnostics = tuple(diagnostics)
        last_diagnostic = self.diagnostics[-1] if self.diagnostics else None
        self.model_id = last_diagnostic.model_id if last_diagnostic else None
        self.http_status_code = (
            last_diagnostic.http_status_code if last_diagnostic else None
        )
        self.error_category = (
            error_category
            or (
                last_diagnostic.error_category
                if last_diagnostic
                else "request_error"
            )
        )
        self.budget_exhausted = budget_exhausted


class _ModelResource(Protocol):
    def generate_content(
        self,
        *,
        model: str,
        contents: str,
        config: types.GenerateContentConfig,
    ) -> Any: ...


class _GenAIClient(Protocol):
    models: _ModelResource

    def close(self) -> None: ...


class LLMClient:
    """Generate structured responses with a total deadline and attempt budget."""

    def __init__(
        self,
        settings: Settings,
        *,
        client: _GenAIClient | None = None,
        max_total_attempts: int = 3,
        max_primary_attempts: int = 2,
        base_delay_seconds: float = 0.5,
        max_delay_seconds: float = 8.0,
        attempt_budget: RequestAttemptBudget | None = None,
        sleep: Callable[[float], None] = time.sleep,
        random_uniform: Callable[[float, float], float] = random.uniform,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if settings.provider != "gemini":
            raise ValueError("Use the configured structured-client factory for non-Gemini providers.")
        if max_total_attempts < 1:
            raise ValueError("max_total_attempts must be at least one.")
        if max_primary_attempts < 1:
            raise ValueError("max_primary_attempts must be at least one.")
        if (
            not math.isfinite(base_delay_seconds)
            or not math.isfinite(max_delay_seconds)
            or base_delay_seconds < 0
            or max_delay_seconds < 0
        ):
            raise ValueError("Retry delays must be finite and non-negative.")
        if (
            not math.isfinite(settings.request_timeout_seconds)
            or settings.request_timeout_seconds <= 0
            or not math.isfinite(settings.total_timeout_seconds)
            or settings.total_timeout_seconds <= 0
        ):
            raise ValueError("Request and total timeouts must be positive and finite.")

        self._settings = settings
        self._max_total_attempts = max_total_attempts
        self._max_primary_attempts = max_primary_attempts
        self.attempt_budget = attempt_budget or RequestAttemptBudget(
            max_total_attempts
        )
        self._base_delay_seconds = base_delay_seconds
        self._max_delay_seconds = max_delay_seconds
        self._sleep = sleep
        self._random_uniform = random_uniform
        self._monotonic = monotonic

        maximum_backoff = sum(
            self._delay_cap(attempt_number)
            for attempt_number in range(1, max_total_attempts)
        )
        available_request_time = settings.total_timeout_seconds - maximum_backoff
        if available_request_time <= 0:
            raise ValueError(
                "GEMINI_TOTAL_TIMEOUT_SECONDS must exceed the maximum retry wait."
            )
        self._attempt_timeout_seconds = min(
            settings.request_timeout_seconds,
            available_request_time / max_total_attempts,
        )
        self._client = (
            client
            if client is not None
            else genai.Client(
                api_key=settings.gemini_api_key,
                http_options=types.HttpOptions(
                    timeout=max(1, int(self._attempt_timeout_seconds * 1000)),
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        )

    def generate_structured(
        self,
        contents: str,
        response_schema: type[ResponseT],
        *,
        system_instruction: str | None = None,
        max_attempts: int | None = None,
        provider_schema: dict[str, Any] | None = None,
        max_output_tokens: int | None = None,
    ) -> GenerationResult[ResponseT]:
        """Return a validated Pydantic response using at most the configured attempts."""
        if not contents.strip():
            raise ValueError("contents must not be empty.")
        if max_attempts is not None and (
            not isinstance(max_attempts, int)
            or isinstance(max_attempts, bool)
            or max_attempts < 1
        ):
            raise ValueError("max_attempts must be a positive integer.")

        request_attempt_limit = min(
            self._max_total_attempts,
            self.attempt_budget.remaining,
            max_attempts if max_attempts is not None else self._max_total_attempts,
        )
        if request_attempt_limit < 1:
            raise LLMClientError(
                "Gemini request was not sent because the shared API attempt budget is exhausted.",
                error_category="attempt_budget_exhausted",
                budget_exhausted=True,
            )
        model_plan = self._build_model_plan(request_attempt_limit)
        attempt_plan = [
            (model_id, fallback_used)
            for model_id, fallback_used, attempt_limit in model_plan
            for _ in range(attempt_limit)
        ][:request_attempt_limit]
        request_config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=provider_schema or response_schema,
            max_output_tokens=max_output_tokens,
            automatic_continuation=False,
            system_instruction=system_instruction,
        )

        started_at = self._monotonic()
        deadline = started_at + self._settings.total_timeout_seconds
        diagnostics: list[RequestDiagnostic] = []

        for attempt_number, (model_id, fallback_used) in enumerate(
            attempt_plan,
            start=1,
        ):
            if (
                deadline - self._monotonic()
                < self._attempt_timeout_seconds
            ):
                raise self._total_timeout_error(diagnostics)

            if not self.attempt_budget.consume():
                raise LLMClientError(
                    "Gemini request stopped because the shared API attempt budget is exhausted.",
                    diagnostics,
                    error_category="attempt_budget_exhausted",
                    budget_exhausted=True,
                )
            request_started_at = self._monotonic()
            try:
                response = self._client.models.generate_content(
                    model=model_id,
                    contents=contents,
                    config=request_config,
                )
            except errors.APIError as exc:
                detail = self._safe_api_error_detail(
                    exc.message,
                    request_contents=contents,
                    system_instruction=system_instruction,
                )
                diagnostic = self._diagnostic(
                    model_id=model_id,
                    started_at=request_started_at,
                    attempt_number=attempt_number,
                    fallback_used=fallback_used,
                    http_status_code=exc.code,
                    error_category=(
                        "transient_api_error"
                        if exc.code in TRANSIENT_STATUS_CODES
                        else "permanent_api_error"
                    ),
                    error_reason=detail,
                )
                diagnostics.append(diagnostic)
                self._log_diagnostic(diagnostic, logging.WARNING)
                can_retry = (
                    exc.code in TRANSIENT_STATUS_CODES
                    and attempt_number < len(attempt_plan)
                )
                if not can_retry:
                    budget_exhausted = (
                        exc.code in TRANSIENT_STATUS_CODES
                        and self.attempt_budget.remaining == 0
                    )
                    raise LLMClientError(
                        (
                            f"Gemini request failed with status {exc.code}; "
                            f"shared API attempt budget exhausted: {detail}"
                            if budget_exhausted
                            else f"Gemini request failed with status {exc.code}: {detail}"
                        ),
                        diagnostics,
                        budget_exhausted=budget_exhausted,
                    ) from exc
                self._wait_before_retry(
                    attempt_number=attempt_number,
                    deadline=deadline,
                    diagnostics=diagnostics,
                )
                continue
            except TRANSIENT_TRANSPORT_ERRORS as exc:
                diagnostic = self._diagnostic(
                    model_id=model_id,
                    started_at=request_started_at,
                    attempt_number=attempt_number,
                    fallback_used=fallback_used,
                    http_status_code=None,
                    error_category=(
                        "timeout" if isinstance(
                            exc,
                            (HTTPXTimeoutException, HTTPX2TimeoutException),
                        )
                        else "connection_error"
                    ),
                )
                diagnostics.append(diagnostic)
                self._log_diagnostic(diagnostic, logging.WARNING)
                if attempt_number >= len(attempt_plan):
                    budget_exhausted = self.attempt_budget.remaining == 0
                    message = (
                        (
                            "Gemini request timed out; shared API attempt budget "
                            "exhausted."
                            if diagnostic.error_category == "timeout"
                            else (
                                "Gemini request failed after a transient network "
                                "error; shared API attempt budget exhausted."
                            )
                        )
                        if budget_exhausted
                        else (
                            "Gemini request timed out after the configured attempt budget."
                            if diagnostic.error_category == "timeout"
                            else "Gemini request failed after a transient network error."
                        )
                    )
                    raise LLMClientError(
                        message,
                        diagnostics,
                        budget_exhausted=budget_exhausted,
                    ) from exc
                self._wait_before_retry(
                    attempt_number=attempt_number,
                    deadline=deadline,
                    diagnostics=diagnostics,
                )
                continue

            try:
                parsed_response = self._parse_response(response, response_schema)
            except LLMClientError as exc:
                diagnostic = self._diagnostic(
                    model_id=model_id,
                    started_at=request_started_at,
                    attempt_number=attempt_number,
                    fallback_used=fallback_used,
                    http_status_code=None,
                    error_category="structured_output_validation",
                )
                diagnostics.append(diagnostic)
                self._log_diagnostic(diagnostic, logging.ERROR)
                raise LLMClientError(str(exc), diagnostics) from exc

            diagnostic = self._diagnostic(
                model_id=model_id,
                started_at=request_started_at,
                attempt_number=attempt_number,
                fallback_used=fallback_used,
                http_status_code=None,
                error_category=None,
            )
            diagnostics.append(diagnostic)
            self._log_diagnostic(diagnostic, logging.INFO)
            duration = self._monotonic() - started_at
            if duration > self._settings.total_timeout_seconds:
                raise self._total_timeout_error(diagnostics)
            return GenerationResult(
                response=parsed_response,
                model_id=model_id,
                request_duration_seconds=duration,
                attempt_count=attempt_number,
                fallback_used=fallback_used,
                diagnostics=tuple(diagnostics),
                actual_model_id=self._actual_model_id(response),
            )

        raise LLMClientError(
            "Gemini generation failed without a response.",
            diagnostics,
        )

    def _build_model_plan(
        self,
        request_attempt_limit: int,
    ) -> list[tuple[str, bool, int]]:
        fallback_model = self._settings.gemini_fallback_model
        if not fallback_model or fallback_model == self._settings.gemini_model:
            return [(self._settings.gemini_model, False, request_attempt_limit)]

        primary_attempts = min(
            self._max_primary_attempts,
            max(1, request_attempt_limit - 1),
        )
        fallback_attempts = request_attempt_limit - primary_attempts
        plan = [(self._settings.gemini_model, False, primary_attempts)]
        if fallback_attempts:
            plan.append((fallback_model, True, fallback_attempts))
        return plan

    def _delay_cap(self, attempt_number: int) -> float:
        return min(
            self._max_delay_seconds,
            self._base_delay_seconds * (2 ** (attempt_number - 1)),
        )

    def _wait_before_retry(
        self,
        *,
        attempt_number: int,
        deadline: float,
        diagnostics: Sequence[RequestDiagnostic],
    ) -> None:
        delay_cap = self._delay_cap(attempt_number)
        delay = self._random_uniform(0.0, delay_cap)
        remaining = deadline - self._monotonic()
        if delay >= remaining:
            raise self._total_timeout_error(diagnostics)
        self._sleep(delay)

    def _diagnostic(
        self,
        *,
        model_id: str,
        started_at: float,
        attempt_number: int,
        fallback_used: bool,
        http_status_code: int | None,
        error_category: str | None,
        error_reason: str | None = None,
    ) -> RequestDiagnostic:
        return RequestDiagnostic(
            model_id=model_id,
            request_duration_seconds=max(0.0, self._monotonic() - started_at),
            attempt_number=attempt_number,
            http_status_code=http_status_code,
            fallback_used=fallback_used,
            error_category=error_category,
            error_reason=error_reason,
        )

    def _safe_api_error_detail(
        self,
        message: str | None,
        *,
        request_contents: str,
        system_instruction: str | None,
    ) -> str:
        detail = message or "No additional details."
        redactions = {
            self._settings.gemini_api_key,
            request_contents,
            system_instruction or "",
        }
        try:
            request_values = json.loads(request_contents)
        except (json.JSONDecodeError, TypeError):
            request_values = None

        def collect_strings(value: Any) -> None:
            if isinstance(value, str):
                if value:
                    redactions.add(value)
                    redactions.add(json.dumps(value, ensure_ascii=True)[1:-1])
            elif isinstance(value, dict):
                for nested_value in value.values():
                    collect_strings(nested_value)
            elif isinstance(value, list):
                for nested_value in value:
                    collect_strings(nested_value)

        collect_strings(request_values)
        for secret in sorted(redactions, key=len, reverse=True):
            if secret:
                detail = detail.replace(secret, "[REDACTED]")
        detail = re.sub(
            r"(?i)\bAIza[0-9A-Za-z_-]{20,}\b",
            "[REDACTED]",
            detail,
        )
        detail = re.sub(
            r"(?i)\bBearer\s+\S+",
            "Bearer [REDACTED]",
            detail,
        )
        detail = re.sub(
            r"""(?i)(api[_-]?key|authorization|access[_-]?token|secret)\s*[:=]\s*['"]?[^,\s;'"}]+""",
            r"\1=[REDACTED]",
            detail,
        )
        return " ".join(detail.split())[:500]

    @staticmethod
    def _log_diagnostic(
        diagnostic: RequestDiagnostic,
        log_level: int,
    ) -> None:
        LOGGER.log(
            log_level,
            (
                "Gemini request diagnostic model_id=%s "
                "request_duration_seconds=%.3f attempt_number=%d "
                "http_status_code=%s fallback_used=%s error_category=%s"
                " error_reason=%s"
            ),
            diagnostic.model_id,
            diagnostic.request_duration_seconds,
            diagnostic.attempt_number,
            diagnostic.http_status_code,
            diagnostic.fallback_used,
            diagnostic.error_category,
            diagnostic.error_reason,
            extra={
                "model_id": diagnostic.model_id,
                "request_duration_seconds": round(
                    diagnostic.request_duration_seconds,
                    3,
                ),
                "attempt_number": diagnostic.attempt_number,
                "http_status_code": diagnostic.http_status_code,
                "fallback_used": diagnostic.fallback_used,
                "error_category": diagnostic.error_category,
                "error_reason": diagnostic.error_reason,
            },
        )

    def _total_timeout_error(
        self,
        diagnostics: Sequence[RequestDiagnostic],
    ) -> LLMClientError:
        return LLMClientError(
            "Gemini total request time budget exceeded.",
            diagnostics,
            error_category="total_timeout",
        )

    @staticmethod
    def _parse_response(
        response: Any,
        response_schema: type[ResponseT],
    ) -> ResponseT:
        parsed = getattr(response, "parsed", None)
        try:
            if parsed is not None:
                return response_schema.model_validate(parsed)
            response_text = getattr(response, "text", None)
            if response_text:
                return response_schema.model_validate_json(response_text)
        except ValidationError as exc:
            raise LLMClientError(
                "Gemini returned data that did not match the requested schema."
            ) from exc

        raise LLMClientError("Gemini returned no structured response.")

    @staticmethod
    def _actual_model_id(response: Any) -> str | None:
        """Return provider-reported model metadata without substituting a request ID."""
        actual_model_id = getattr(response, "model_version", None)
        return str(actual_model_id) if actual_model_id is not None else None

    def close(self) -> None:
        """Release the SDK's underlying HTTP resources."""
        self._client.close()

    def __enter__(self) -> LLMClient:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


def create_structured_client(settings, **kwargs):
    if settings.provider == "groq":
        from providers.groq_provider import GroqStructuredClient
        return GroqStructuredClient(settings, **kwargs)
    return LLMClient(settings, **kwargs)
