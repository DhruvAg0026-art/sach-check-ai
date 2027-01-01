"""Independent settings for the evidence-grounded verification judge."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from dotenv import load_dotenv

from core.config import ConfigurationError


@dataclass(frozen=True)
class VerificationSettings:
    provider: str = "mock"
    model: str = ""
    gemini_api_key: str = field(default="", repr=False)
    request_timeout_seconds: float = 30.0
    total_timeout_seconds: float = 60.0
    max_attempts_per_claim: int = 1
    max_evidence_per_claim: int = 5
    groq_api_key: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        normalized_provider = self.provider.strip().lower()
        if normalized_provider not in {"mock", "gemini", "groq"}:
            raise ConfigurationError(
                "VERIFIER_PROVIDER must be mock, gemini or groq."
            )
        if normalized_provider == "groq" and (not self.groq_api_key.strip() or not self.model.strip()):
            raise ConfigurationError("Groq verification requires GROQ_API_KEY and VERIFIER_MODEL.")
        if normalized_provider == "gemini":
            if not self.gemini_api_key.strip():
                raise ConfigurationError(
                    "Set GEMINI_API_KEY or VERIFIER_GEMINI_API_KEY for Gemini verification."
                )
            if not self.model.strip():
                raise ConfigurationError(
                    "VERIFIER_MODEL is required for the Gemini verifier; "
                    "it is not inherited from GEMINI_MODEL."
                )
        if (
            not math.isfinite(self.request_timeout_seconds)
            or self.request_timeout_seconds <= 0
            or not math.isfinite(self.total_timeout_seconds)
            or self.total_timeout_seconds <= 0
        ):
            raise ConfigurationError(
                "Verifier request and total timeouts must be positive finite numbers."
            )
        if (
            isinstance(self.max_attempts_per_claim, bool)
            or not isinstance(self.max_attempts_per_claim, int)
            or not 1 <= self.max_attempts_per_claim <= 5
        ):
            raise ConfigurationError(
                "VERIFIER_MAX_ATTEMPTS_PER_CLAIM must be from 1 to 5."
            )
        if (
            isinstance(self.max_evidence_per_claim, bool)
            or not isinstance(self.max_evidence_per_claim, int)
            or not 1 <= self.max_evidence_per_claim <= 20
        ):
            raise ConfigurationError(
                "VERIFIER_MAX_EVIDENCE_PER_CLAIM must be from 1 to 20."
            )
        object.__setattr__(self, "provider", normalized_provider)
        object.__setattr__(self, "model", self.model.strip())
        object.__setattr__(self, "gemini_api_key", self.gemini_api_key.strip())

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        dotenv_path: Path | None = None,
        *,
        provider_override: str | None = None,
        max_attempts_override: int | None = None,
    ) -> VerificationSettings:
        if environ is None:
            load_dotenv(
                dotenv_path
                or Path(__file__).resolve().parents[1] / ".env",
                override=False,
            )
            source = os.environ
        else:
            source = environ

        provider = (
            provider_override
            or source.get("VERIFIER_PROVIDER", "mock")
        ).strip().lower()
        attempts_value = (
            max_attempts_override
            if max_attempts_override is not None
            else cls._integer(
                source.get("VERIFIER_MAX_ATTEMPTS_PER_CLAIM", "1"),
                "VERIFIER_MAX_ATTEMPTS_PER_CLAIM",
            )
        )
        return cls(
            provider=provider,
            model=source.get("VERIFIER_MODEL", ""),
            gemini_api_key=(
                source.get("VERIFIER_GEMINI_API_KEY", "").strip()
                or source.get("GEMINI_API_KEY", "")
            ),
            groq_api_key=source.get("VERIFIER_GROQ_API_KEY", "").strip() or source.get("GROQ_API_KEY", "").strip(),
            request_timeout_seconds=cls._number(
                source.get("VERIFIER_TIMEOUT_SECONDS", "30"),
                "VERIFIER_TIMEOUT_SECONDS",
            ),
            total_timeout_seconds=cls._number(
                source.get("VERIFIER_TOTAL_TIMEOUT_SECONDS", "60"),
                "VERIFIER_TOTAL_TIMEOUT_SECONDS",
            ),
            max_attempts_per_claim=attempts_value,
            max_evidence_per_claim=cls._integer(
                source.get("VERIFIER_MAX_EVIDENCE_PER_CLAIM", "5"),
                "VERIFIER_MAX_EVIDENCE_PER_CLAIM",
            ),
        )

    @staticmethod
    def _integer(value: str, name: str) -> int:
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise ConfigurationError(f"{name} must be an integer.") from exc

    @staticmethod
    def _number(value: str, name: str) -> float:
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise ConfigurationError(
                f"{name} must be a positive finite number."
            ) from exc
