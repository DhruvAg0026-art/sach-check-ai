"""Gemini target provider with bounded, shared-budget raw-text requests."""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from typing import Any

from google import genai
from google.genai import errors, types
from httpx import ConnectError as HTTPXConnectError
from httpx import TimeoutException as HTTPXTimeoutException
from httpx2 import ConnectError as HTTPX2ConnectError
from httpx2 import TimeoutException as HTTPX2TimeoutException

from core.llm_client import RequestAttemptBudget, TRANSIENT_STATUS_CODES
from core.target_config import TargetSettings
from providers.base import (
    ProviderRequest,
    ProviderResponse,
    TargetProvider,
    TargetProviderError,
)
from schemas.target import TargetRequestDiagnostic

TRANSIENT_TRANSPORT_ERRORS = (
    HTTPXConnectError,
    HTTPXTimeoutException,
    HTTPX2ConnectError,
    HTTPX2TimeoutException,
)


class GeminiTargetProvider(TargetProvider):
    """Call one explicitly selected Gemini model and return its raw response."""

    name = "gemini"

    def __init__(
        self,
        settings: TargetSettings,
        *,
        client: Any | None = None,
        client_factory: Callable[..., Any] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        base_delay_seconds: float = 0.5,
        max_delay_seconds: float = 4.0,
    ) -> None:
        if settings.provider != self.name:
            raise ValueError("GeminiTargetProvider requires Gemini target settings.")
        if not settings.api_key:
            raise ValueError("Gemini target credentials are not configured.")
        if (
            not math.isfinite(base_delay_seconds)
            or not math.isfinite(max_delay_seconds)
            or base_delay_seconds < 0
            or max_delay_seconds < 0
        ):
            raise ValueError("Retry delays must be finite and non-negative.")
        self._settings = settings
        self._sleep = sleep
        self._monotonic = monotonic
        self._base_delay_seconds = base_delay_seconds
        self._max_delay_seconds = max_delay_seconds
        if client is not None:
            self._client = client
        else:
            factory = client_factory or genai.Client
            maximum_backoff = sum(
                min(
                    max_delay_seconds,
                    base_delay_seconds * (2 ** (attempt - 1)),
                )
                for attempt in range(1, settings.max_attempts)
            )
            request_timeout = min(
                settings.request_timeout_seconds,
                max(
                    0.001,
                    (settings.total_timeout_seconds - maximum_backoff)
                    / settings.max_attempts,
                ),
            )
            self._client = factory(
                api_key=settings.api_key,
                http_options=types.HttpOptions(
                    timeout=max(1, int(request_timeout * 1000)),
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )

    def generate(
        self,
        request: ProviderRequest,
        *,
        attempt_budget: RequestAttemptBudget,
        max_attempts: int,
        reserve_attempts: int = 0,
    ) -> ProviderResponse:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least one.")
        if reserve_attempts < 0:
            raise ValueError("reserve_attempts must not be negative.")
        if not math.isfinite(request.timeout_seconds) or request.timeout_seconds <= 0:
            raise ValueError("Request timeout must be positive and finite.")
        if (
            not math.isfinite(request.total_timeout_seconds)
            or request.total_timeout_seconds <= 0
        ):
            raise ValueError("Total timeout must be positive and finite.")
        if (
            request.timeout_seconds != self._settings.request_timeout_seconds
            or request.total_timeout_seconds
            != self._settings.total_timeout_seconds
        ):
            raise ValueError(
                "Provider request timeouts must match target configuration."
            )

        available = max(0, attempt_budget.remaining - reserve_attempts)
        attempt_limit = min(max_attempts, self._settings.max_attempts, available)
        if attempt_limit == 0:
            raise TargetProviderError(
                "attempt_budget_exhausted",
                attempt_count=0,
                safe_message="Target request was not sent because the shared target attempt budget is exhausted.",
            )

        started = self._monotonic()
        deadline = started + request.total_timeout_seconds
        diagnostics: list[TargetRequestDiagnostic] = []
        for attempt_number in range(1, attempt_limit + 1):
            remaining_time = deadline - self._monotonic()
            if remaining_time <= 0:
                raise TargetProviderError(
                    "timeout",
                    attempt_count=len(diagnostics),
                    diagnostics=diagnostics,
                    safe_message="Target request exceeded its configured total timeout.",
                )
            if not attempt_budget.consume():
                raise TargetProviderError(
                    "attempt_budget_exhausted",
                    attempt_count=len(diagnostics),
                    diagnostics=diagnostics,
                    safe_message="Target request stopped because the shared target attempt budget is exhausted.",
                )

            request_started = self._monotonic()
            try:
                response = self._client.models.generate_content(
                    model=request.model_id,
                    contents=request.prompt,
                    config=types.GenerateContentConfig(
                        temperature=request.temperature,
                        max_output_tokens=request.max_output_tokens,
                    ),
                )
            except errors.APIError as exc:
                category = self._api_error_category(exc.code)
                diagnostic = self._diagnostic(
                    request,
                    attempt_number,
                    request_started,
                    exc.code,
                    category,
                )
                diagnostics.append(diagnostic)
                should_retry = (
                    category in {"transient_error", "rate_limited"}
                    and attempt_number < attempt_limit
                )
                if not should_retry:
                    raise TargetProviderError(
                        category,
                        attempt_count=len(diagnostics),
                        diagnostics=diagnostics,
                        safe_message=self._safe_error_message(category),
                    ) from exc
                self._wait_before_retry(
                    attempt_number,
                    deadline,
                    diagnostics,
                )
                continue
            except TRANSIENT_TRANSPORT_ERRORS as exc:
                category = (
                    "timeout"
                    if isinstance(
                        exc,
                        (HTTPXTimeoutException, HTTPX2TimeoutException),
                    )
                    else "connection_error"
                )
                diagnostics.append(
                    self._diagnostic(
                        request,
                        attempt_number,
                        request_started,
                        None,
                        category,
                    )
                )
                if attempt_number >= attempt_limit:
                    raise TargetProviderError(
                        category,
                        attempt_count=len(diagnostics),
                        diagnostics=diagnostics,
                        safe_message=self._safe_error_message(category),
                    ) from exc
                self._wait_before_retry(
                    attempt_number,
                    deadline,
                    diagnostics,
                )
                continue

            diagnostic = self._diagnostic(
                request,
                attempt_number,
                request_started,
                None,
                None,
            )
            diagnostics.append(diagnostic)
            return self._response_from_sdk(
                response,
                len(diagnostics),
                diagnostics,
            )

        category = (
            diagnostics[-1].error_category if diagnostics else "provider_error"
        ) or "provider_error"
        raise TargetProviderError(
            category,
            attempt_count=len(diagnostics),
            diagnostics=diagnostics,
            safe_message=self._safe_error_message(category),
        )

    def _wait_before_retry(
        self,
        attempt_number: int,
        deadline: float,
        diagnostics: list[TargetRequestDiagnostic],
    ) -> None:
        delay = min(
            self._max_delay_seconds,
            self._base_delay_seconds * (2 ** (attempt_number - 1)),
        )
        if self._monotonic() + delay >= deadline:
            raise TargetProviderError(
                "timeout",
                attempt_count=len(diagnostics),
                diagnostics=diagnostics,
                safe_message="Target request exceeded its configured total timeout.",
            )
        self._sleep(delay)

    def _diagnostic(
        self,
        request: ProviderRequest,
        attempt_number: int,
        started_at: float,
        status_code: int | None,
        category: str | None,
    ) -> TargetRequestDiagnostic:
        return TargetRequestDiagnostic(
            requested_model_id=request.model_id,
            request_latency_seconds=max(
                0.0,
                self._monotonic() - started_at,
            ),
            attempt_number=attempt_number,
            http_status_code=status_code,
            error_category=category,
        )

    @staticmethod
    def _api_error_category(status_code: int | None) -> str:
        if status_code in TRANSIENT_STATUS_CODES:
            return "rate_limited" if status_code == 429 else "transient_error"
        if status_code in {401, 403}:
            return "invalid_credentials"
        if status_code in {400, 404}:
            return "configuration_error"
        return "provider_error"

    @staticmethod
    def _safe_error_message(category: str) -> str:
        return {
            "rate_limited": "Target provider rate limit was reached.",
            "transient_error": "Target provider returned a transient error.",
            "invalid_credentials": "Target provider authentication failed.",
            "configuration_error": "Target provider configuration was rejected.",
            "timeout": "Target provider request timed out.",
            "connection_error": "Target provider connection failed.",
            "provider_error": "Target provider request failed.",
        }.get(category, "Target provider request failed.")

    @staticmethod
    def _response_from_sdk(
        response: Any,
        attempt_count: int,
        diagnostics: list[TargetRequestDiagnostic],
    ) -> ProviderResponse:
        try:
            text = getattr(response, "text", None)
        except (AttributeError, ValueError):
            text = None
        usage = getattr(response, "usage_metadata", None)
        candidates = getattr(response, "candidates", None) or []
        candidate = candidates[0] if candidates else None
        finish_reason = getattr(candidate, "finish_reason", None)
        if finish_reason is not None:
            finish_reason = getattr(finish_reason, "name", finish_reason)
            finish_reason = str(finish_reason)

        prompt_feedback = getattr(response, "prompt_feedback", None)
        block_reason = getattr(prompt_feedback, "block_reason", None)
        normalized_block_reason = str(block_reason).upper()
        blocked = (
            bool(block_reason)
            and normalized_block_reason not in {
                "NONE",
                "BLOCK_REASON_UNSPECIFIED",
            }
        ) or str(finish_reason).upper() in {
            "SAFETY",
            "RECITATION",
            "BLOCKLIST",
            "PROHIBITED_CONTENT",
            "SPII",
        }
        actual_model = getattr(response, "model_version", None)
        if actual_model is not None:
            actual_model = str(actual_model)

        return ProviderResponse(
            text=text,
            actual_model_id=actual_model,
            attempt_count=attempt_count,
            input_tokens=getattr(usage, "prompt_token_count", None),
            output_tokens=getattr(usage, "candidates_token_count", None),
            finish_reason=finish_reason,
            blocked=blocked,
            diagnostics=tuple(diagnostics),
        )
