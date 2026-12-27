"""Explicit, extensible registry of evidence search providers."""

from __future__ import annotations

from collections.abc import Callable

from core.search_config import SearchSettings
from providers.mock_search_provider import MockSearchProvider
from providers.search_base import SearchProvider
from providers.tavily_provider import TavilySearchProvider

SearchProviderFactory = Callable[[SearchSettings], SearchProvider]


def _create_tavily(settings: SearchSettings) -> SearchProvider:
    return TavilySearchProvider(settings)


def _create_mock(_settings: SearchSettings) -> SearchProvider:
    return MockSearchProvider()


_SEARCH_PROVIDERS: dict[str, SearchProviderFactory] = {
    "tavily": _create_tavily,
    "mock": _create_mock,
}


def register_search_provider(
    name: str,
    factory: SearchProviderFactory,
) -> None:
    normalized_name = name.strip().lower()
    if not normalized_name:
        raise ValueError("Search provider name must not be blank.")
    if not callable(factory):
        raise TypeError("Search provider factory must be callable.")
    _SEARCH_PROVIDERS[normalized_name] = factory


def create_search_provider(
    name: str,
    settings: SearchSettings,
) -> SearchProvider:
    normalized_name = name.strip().lower()
    factory = _SEARCH_PROVIDERS.get(normalized_name)
    if factory is None:
        raise ValueError(f"Unsupported search provider: {normalized_name}")
    return factory(settings)
