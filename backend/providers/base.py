"""Provider-independent contract for stateless target model requests."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Sequence

from core.llm_client import RequestAttemptBudget
from schemas.target import TargetRequestDiagnostic


@dataclass(frozen=True)
class ProviderRequest:
    """Only target input text and target model settings cross this boundary."""

    prompt: str
    model_id: str
    temperature: float
    max_output_tokens: int
    timeout_seconds: float
    total_timeout_seconds: float

    def __post_init__(self) -> None:
        if not self.prompt.strip():
            raise ValueError("Target prompt must not be empty.")
        if not self.model_id.strip():
            raise ValueError("Target model ID must not be empty.")


@dataclass(frozen=True)
class ProviderResponse:
    """Raw response and provider-reported metadata; unknowns remain None."""

    text: str | None
    actual_model_id: str | None
    attempt_count: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    finish_reason: str | None = None
    blocked: bool = False
    diagnostics: tuple[TargetRequestDiagnostic, ...] = field(default_factory=tuple)


class TargetProviderError(RuntimeError):
    """Sanitized provider failure without exception messages or credentials."""

    def __init__(
        self,
        category: str,
        *,
        attempt_count: int,
        diagnostics: Sequence[TargetRequestDiagnostic] = (),
        safe_message: str | None = None,
    ) -> None:
        self.category = category
        self.attempt_count = attempt_count
        self.diagnostics = tuple(diagnostics)
        self.safe_message = safe_message or category.replace("_", " ")
        super().__init__(self.safe_message)


class TargetProvider(ABC):
    """Extensible interface implemented by target model providers."""

    name: str

    @abstractmethod
    def generate(
        self,
        request: ProviderRequest,
        *,
        attempt_budget: RequestAttemptBudget,
        max_attempts: int,
        reserve_attempts: int = 0,
    ) -> ProviderResponse:
        """Generate one raw response with bounded target-only API attempts."""

