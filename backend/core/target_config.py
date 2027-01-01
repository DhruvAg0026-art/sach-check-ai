"""Independent runtime configuration for target-model execution."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from dotenv import load_dotenv


class TargetConfigurationError(ValueError):
    """Raised when target-provider configuration is missing or invalid."""


@dataclass(frozen=True)
class TargetSettings:
    """Target settings; credentials are excluded from representations and output."""

    provider: str
    model: str
    api_key: str = field(default="", repr=False)
    request_timeout_seconds: float = 30.0
    total_timeout_seconds: float = 90.0
    max_attempts: int = 3
    temperature: float = 0.2
    max_output_tokens: int = 1024

    def __post_init__(self) -> None:
        normalized_provider = self.provider.strip().lower()
        normalized_model = self.model.strip()
        if not normalized_provider:
            raise TargetConfigurationError("TARGET_PROVIDER must not be blank.")
        if not normalized_model:
            raise TargetConfigurationError("TARGET_MODEL must not be blank.")
        if (
            not math.isfinite(self.request_timeout_seconds)
            or self.request_timeout_seconds <= 0
        ):
            raise TargetConfigurationError(
                "TARGET_TIMEOUT_SECONDS must be a positive finite number."
            )
        if (
            not math.isfinite(self.total_timeout_seconds)
            or self.total_timeout_seconds <= 0
        ):
            raise TargetConfigurationError(
                "TARGET_TOTAL_TIMEOUT_SECONDS must be a positive finite number."
            )
        if (
            not isinstance(self.max_attempts, int)
            or isinstance(self.max_attempts, bool)
            or self.max_attempts < 1
        ):
            raise TargetConfigurationError(
                "TARGET_MAX_ATTEMPTS must be a positive integer."
            )
        if (
            not math.isfinite(self.temperature)
            or not 0 <= self.temperature <= 2
        ):
            raise TargetConfigurationError(
                "TARGET_TEMPERATURE must be between 0 and 2."
            )
        if (
            not isinstance(self.max_output_tokens, int)
            or isinstance(self.max_output_tokens, bool)
            or self.max_output_tokens < 1
        ):
            raise TargetConfigurationError(
                "TARGET_MAX_OUTPUT_TOKENS must be a positive integer."
            )
        object.__setattr__(self, "provider", normalized_provider)
        object.__setattr__(self, "model", normalized_model)

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        dotenv_path: Path | None = None,
        *,
        provider_override: str | None = None,
        model_override: str | None = None,
        max_attempts_override: int | None = None,
    ) -> TargetSettings:
        """Load target settings, optionally overriding provider/model/budget."""
        if environ is None:
            load_dotenv(
                dotenv_path
                or Path(__file__).resolve().parents[1] / ".env",
                override=False,
            )
            source = os.environ
        else:
            source = environ

        provider = (provider_override or source.get("TARGET_PROVIDER", "gemini"))
        provider = provider.strip().lower()
        if not provider:
            raise TargetConfigurationError("TARGET_PROVIDER must not be blank.")

        model = (
            model_override
            if model_override is not None
            else source.get("TARGET_MODEL", "")
        ).strip()
        if not model and provider == "mock":
            model = "deterministic-mock"
        if not model:
            raise TargetConfigurationError(
                "TARGET_MODEL is required for the selected target provider."
            )

        api_key = ""
        if provider == "groq":
            api_key = source.get("TARGET_GROQ_API_KEY", "").strip() or source.get("GROQ_API_KEY", "").strip()
            if not api_key:
                raise TargetConfigurationError("Set GROQ_API_KEY or TARGET_GROQ_API_KEY.")
        elif provider == "gemini":
            api_key = source.get("TARGET_GEMINI_API_KEY", "").strip()
            if not api_key:
                api_key = source.get("GEMINI_API_KEY", "").strip()
            if not api_key:
                raise TargetConfigurationError(
                    "Set TARGET_GEMINI_API_KEY or GEMINI_API_KEY for the Gemini target."
                )

        request_timeout_seconds = cls._positive_float(
            source.get("TARGET_TIMEOUT_SECONDS", "30"),
            "TARGET_TIMEOUT_SECONDS",
        )
        total_timeout_seconds = cls._positive_float(
            source.get("TARGET_TOTAL_TIMEOUT_SECONDS", "90"),
            "TARGET_TOTAL_TIMEOUT_SECONDS",
        )
        temperature = cls._nonnegative_float(
            source.get("TARGET_TEMPERATURE", "0.2"),
            "TARGET_TEMPERATURE",
        )
        if temperature > 2:
            raise TargetConfigurationError(
                "TARGET_TEMPERATURE must be between 0 and 2."
            )

        max_attempts = (
            max_attempts_override
            if max_attempts_override is not None
            else cls._positive_integer(
                source.get("TARGET_MAX_ATTEMPTS", "3"),
                "TARGET_MAX_ATTEMPTS",
            )
        )
        if (
            not isinstance(max_attempts, int)
            or isinstance(max_attempts, bool)
            or max_attempts < 1
        ):
            raise TargetConfigurationError(
                "TARGET_MAX_ATTEMPTS must be a positive integer."
            )
        max_output_tokens = cls._positive_integer(
            source.get("TARGET_MAX_OUTPUT_TOKENS", "1024"),
            "TARGET_MAX_OUTPUT_TOKENS",
        )

        return cls(
            provider=provider,
            model=model,
            api_key=api_key,
            request_timeout_seconds=request_timeout_seconds,
            total_timeout_seconds=total_timeout_seconds,
            max_attempts=max_attempts,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

    @staticmethod
    def _positive_float(value: str, name: str) -> float:
        parsed = TargetSettings._nonnegative_float(value, name)
        if parsed <= 0:
            raise TargetConfigurationError(f"{name} must be a positive number.")
        return parsed

    @staticmethod
    def _nonnegative_float(value: str, name: str) -> float:
        try:
            parsed = float(value)
        except (TypeError, ValueError) as exc:
            raise TargetConfigurationError(
                f"{name} must be a finite number."
            ) from exc
        if not math.isfinite(parsed) or parsed < 0:
            raise TargetConfigurationError(f"{name} must be a finite number.")
        return parsed

    @staticmethod
    def _positive_integer(value: str, name: str) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError) as exc:
            raise TargetConfigurationError(
                f"{name} must be a positive integer."
            ) from exc
        if parsed < 1:
            raise TargetConfigurationError(f"{name} must be a positive integer.")
        return parsed
