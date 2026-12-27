"""Deterministic provider for offline examples and tests."""

from __future__ import annotations

from collections.abc import Sequence

from core.llm_client import RequestAttemptBudget
from providers.base import (
    ProviderRequest,
    ProviderResponse,
    TargetProvider,
    TargetProviderError,
)


class MockTargetProvider(TargetProvider):
    """Return configured responses without consuming an API attempt budget."""

    name = "mock"

    def __init__(
        self,
        responses: Sequence[str | ProviderResponse | TargetProviderError] = (),
    ) -> None:
        self._responses = list(responses)
        self._next_response_index = 0
        self.calls: list[ProviderRequest] = []

    def generate(
        self,
        request: ProviderRequest,
        *,
        attempt_budget: RequestAttemptBudget,
        max_attempts: int,
        reserve_attempts: int = 0,
    ) -> ProviderResponse:
        del attempt_budget, max_attempts, reserve_attempts
        self.calls.append(request)
        if self._responses:
            response = self._responses[
                self._next_response_index % len(self._responses)
            ]
            self._next_response_index += 1
            if isinstance(response, TargetProviderError):
                raise response
            if isinstance(response, ProviderResponse):
                return response
            return ProviderResponse(
                text=response,
                actual_model_id=request.model_id,
                attempt_count=0,
            )
        return ProviderResponse(
            text=f"Mock response: {request.prompt}",
            actual_model_id=request.model_id,
            attempt_count=0,
        )
