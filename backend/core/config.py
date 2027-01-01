"""Secure application configuration loading."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Mapping

from dotenv import load_dotenv


class ConfigurationError(ValueError):
    """Raised when required application configuration is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    """Runtime settings required by the Gemini-backed generation engine."""

    gemini_api_key: str = field(repr=False)
    gemini_model: str
    gemini_fallback_model: str | None = None
    request_timeout_seconds: float = 30.0
    total_timeout_seconds: float = 90.0
    provider: str = "gemini"
    groq_api_key: str = field(default="", repr=False)
    groq_model: str = ""

    @property
    def model_id(self):
        return self.groq_model if self.provider == "groq" else self.gemini_model

    def with_model(self, model):
        return replace(self, groq_model=model) if self.provider == "groq" else replace(self, gemini_model=model)

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        dotenv_path: Path | None = None,
    ) -> Settings:
        """Load and validate settings without displaying secret values."""
        if environ is None:
            load_dotenv(
                dotenv_path
                or Path(__file__).resolve().parents[1] / ".env",
                override=False,
            )
            source = os.environ
        else:
            source = environ

        provider = live_provider(source)
        if provider == "groq":
            key, model = source.get("GROQ_API_KEY", "").strip(), source.get("GROQ_MODEL", "").strip()
            if not key or not model:
                raise ConfigurationError("GROQ_API_KEY and GROQ_MODEL are required.")
            try:
                timeout = float(source.get("GROQ_TIMEOUT_SECONDS", "30"))
                total = float(source.get("GROQ_TOTAL_TIMEOUT_SECONDS", "90"))
            except ValueError as exc:
                raise ConfigurationError("Invalid Groq timeout.") from exc
            if not all(math.isfinite(v) and v > 0 for v in (timeout, total)):
                raise ConfigurationError("Groq timeouts must be positive and finite.")
            return cls("", "", request_timeout_seconds=timeout, total_timeout_seconds=total,
                       provider="groq", groq_api_key=key, groq_model=model)

        api_key = source.get("GEMINI_API_KEY", "").strip()
        model = source.get("GEMINI_MODEL", "").strip()
        fallback_model = source.get("GEMINI_FALLBACK_MODEL", "").strip() or None
        if (
            fallback_model
            and fallback_model.removeprefix("models/")
            == model.removeprefix("models/")
        ):
            fallback_model = None
        missing = [
            name
            for name, value in (
                ("GEMINI_API_KEY", api_key),
                ("GEMINI_MODEL", model),
            )
            if not value
        ]
        if missing:
            raise ConfigurationError(
                "Missing required configuration: " + ", ".join(missing)
            )

        timeout_value = source.get("GEMINI_TIMEOUT_SECONDS", "30").strip()
        try:
            timeout_seconds = float(timeout_value)
        except ValueError as exc:
            raise ConfigurationError(
                "GEMINI_TIMEOUT_SECONDS must be a positive number."
            ) from exc
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ConfigurationError(
                "GEMINI_TIMEOUT_SECONDS must be a positive number."
            )

        total_timeout_value = source.get("GEMINI_TOTAL_TIMEOUT_SECONDS", "90").strip()
        try:
            total_timeout_seconds = float(total_timeout_value)
        except ValueError as exc:
            raise ConfigurationError(
                "GEMINI_TOTAL_TIMEOUT_SECONDS must be a positive number."
            ) from exc
        if not math.isfinite(total_timeout_seconds) or total_timeout_seconds <= 0:
            raise ConfigurationError(
                "GEMINI_TOTAL_TIMEOUT_SECONDS must be a positive number."
            )

        return cls(
            gemini_api_key=api_key,
            gemini_model=model,
            gemini_fallback_model=fallback_model,
            request_timeout_seconds=timeout_seconds,
            total_timeout_seconds=total_timeout_seconds,
        )


def live_provider(environ=None):
    """One explicit live LLM family; no fallback to a different family."""
    if environ is None:
        load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
        environ = os.environ
    value = environ.get("LLM_PROVIDER", "gemini").strip().lower()
    if value not in {"gemini", "groq"}:
        raise ConfigurationError("LLM_PROVIDER must be gemini or groq.")
    return value
