"""Explicitly selected, extensible target provider registry."""

from __future__ import annotations

from collections.abc import Callable

from core.target_config import TargetSettings
from providers.base import TargetProvider
from providers.gemini_provider import GeminiTargetProvider
from providers.mock_provider import MockTargetProvider
from providers.groq_provider import GroqTargetProvider

ProviderFactory = Callable[[TargetSettings], TargetProvider]


def _create_gemini(settings: TargetSettings) -> TargetProvider:
    return GeminiTargetProvider(settings)


def _create_mock(_settings: TargetSettings) -> TargetProvider:
    return MockTargetProvider()


_PROVIDERS: dict[str, ProviderFactory] = {
    "gemini": _create_gemini,
    "mock": _create_mock,
    "groq": GroqTargetProvider,
}


def register_provider(name: str, factory: ProviderFactory) -> None:
    """Register a future provider without adding implicit fallback behavior."""
    normalized_name = name.strip().lower()
    if not normalized_name:
        raise ValueError("Provider name must not be blank.")
    if not callable(factory):
        raise TypeError("Provider factory must be callable.")
    _PROVIDERS[normalized_name] = factory


def create_provider(name: str, settings: TargetSettings) -> TargetProvider:
    """Create only the provider explicitly selected by the caller."""
    normalized_name = name.strip().lower()
    factory = _PROVIDERS.get(normalized_name)
    if factory is None:
        raise ValueError(f"Unsupported target provider: {normalized_name}")
    return factory(settings)
