"""Independent configuration for evidence search providers."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from dotenv import load_dotenv


class SearchConfigurationError(ValueError):
    """Raised when search settings are missing or invalid."""


@dataclass(frozen=True)
class SearchSettings:
    """Search configuration; provider credentials never appear in repr output."""

    provider: str = "tavily"
    tavily_api_key: str = field(default="", repr=False)
    search_depth: str = "basic"
    max_results: int = 5
    request_timeout_seconds: float = 15.0
    max_attempts: int = 2
    total_timeout_seconds: float = 45.0
    max_queries_per_claim: int = 3

    def __post_init__(self) -> None:
        provider = self.provider.strip().lower()
        depth = self.search_depth.strip().lower()
        if not provider:
            raise SearchConfigurationError("SEARCH_PROVIDER must not be blank.")
        if depth not in {"basic", "advanced", "fast", "ultra-fast"}:
            raise SearchConfigurationError(
                "SEARCH_DEPTH must be basic, advanced, fast, or ultra-fast."
            )
        if not self._positive_finite(self.request_timeout_seconds):
            raise SearchConfigurationError(
                "SEARCH_TIMEOUT_SECONDS must be a positive finite number."
            )
        if not self._positive_finite(self.total_timeout_seconds):
            raise SearchConfigurationError(
                "SEARCH_TOTAL_TIMEOUT_SECONDS must be a positive finite number."
            )
        self._validate_integer(self.max_results, 1, 20, "SEARCH_MAX_RESULTS")
        self._validate_integer(self.max_attempts, 1, 20, "SEARCH_MAX_ATTEMPTS")
        self._validate_integer(
            self.max_queries_per_claim,
            1,
            10,
            "SEARCH_MAX_QUERIES_PER_CLAIM",
        )
        object.__setattr__(self, "provider", provider)
        object.__setattr__(self, "search_depth", depth)
        object.__setattr__(self, "tavily_api_key", self.tavily_api_key.strip())

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        dotenv_path: Path | None = None,
        *,
        provider_override: str | None = None,
        max_attempts_override: int | None = None,
        max_queries_override: int | None = None,
    ) -> SearchSettings:
        if environ is None:
            load_dotenv(
                dotenv_path
                or Path(__file__).resolve().parents[1] / ".env",
                override=False,
            )
            source = os.environ
        else:
            source = environ

        provider = (provider_override or source.get("SEARCH_PROVIDER", "tavily"))
        provider = provider.strip().lower()
        api_key = source.get("TAVILY_API_KEY", "").strip()
        if provider == "tavily" and not api_key:
            raise SearchConfigurationError(
                "Set TAVILY_API_KEY for the Tavily search provider."
            )

        return cls(
            provider=provider,
            tavily_api_key=api_key,
            search_depth=source.get("SEARCH_DEPTH", "basic"),
            max_results=cls._integer(
                source.get("SEARCH_MAX_RESULTS", "5"),
                "SEARCH_MAX_RESULTS",
            ),
            request_timeout_seconds=cls._number(
                source.get("SEARCH_TIMEOUT_SECONDS", "15"),
                "SEARCH_TIMEOUT_SECONDS",
            ),
            max_attempts=(
                max_attempts_override
                if max_attempts_override is not None
                else cls._integer(
                    source.get("SEARCH_MAX_ATTEMPTS", "2"),
                    "SEARCH_MAX_ATTEMPTS",
                )
            ),
            total_timeout_seconds=cls._number(
                source.get("SEARCH_TOTAL_TIMEOUT_SECONDS", "45"),
                "SEARCH_TOTAL_TIMEOUT_SECONDS",
            ),
            max_queries_per_claim=(
                max_queries_override
                if max_queries_override is not None
                else cls._integer(
                    source.get("SEARCH_MAX_QUERIES_PER_CLAIM", "3"),
                    "SEARCH_MAX_QUERIES_PER_CLAIM",
                )
            ),
        )

    @staticmethod
    def _positive_finite(value: float) -> bool:
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            and value > 0
        )

    @staticmethod
    def _validate_integer(value: int, minimum: int, maximum: int, name: str) -> None:
        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or value < minimum
            or value > maximum
        ):
            raise SearchConfigurationError(
                f"{name} must be an integer from {minimum} to {maximum}."
            )

    @staticmethod
    def _integer(value: str, name: str) -> int:
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise SearchConfigurationError(f"{name} must be an integer.") from exc

    @staticmethod
    def _number(value: str, name: str) -> float:
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise SearchConfigurationError(
                f"{name} must be a positive finite number."
            ) from exc
