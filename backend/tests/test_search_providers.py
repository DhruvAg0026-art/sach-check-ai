from __future__ import annotations

from typing import Any

import pytest
import requests
from tavily.errors import (
    BadRequestError,
    TimeoutError as TavilyTimeoutError,
    UsageLimitExceededError,
)

from core.search_config import SearchConfigurationError, SearchSettings
from providers.mock_search_provider import MockSearchProvider
from providers.search_base import (
    SearchHit,
    SearchProviderError,
    SearchRequest,
    SearchResponse,
)
from providers.search_registry import (
    create_search_provider,
    register_search_provider,
)
from providers.tavily_provider import TavilySearchProvider


class FakeTavilyClient:
    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def search(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.response


def make_request() -> SearchRequest:
    return SearchRequest(
        query="Earth third planet primary source",
        search_depth="basic",
        max_results=4,
        timeout_seconds=7,
    )


def test_tavily_provider_passes_bounded_search_options_and_maps_metadata() -> None:
    client = FakeTavilyClient(
        {
            "results": [
                {
                    "title": "Planet facts",
                    "url": "https://example.org/earth",
                    "content": "Earth is the third planet.",
                    "score": 0.87,
                    "published_date": "2025-01-02",
                    "raw_content": None,
                }
            ]
        }
    )
    settings = SearchSettings(
        provider="tavily",
        tavily_api_key="test-key",
    )

    response = TavilySearchProvider(settings, client=client).search(make_request())

    assert client.calls == [
        {
            "query": "Earth third planet primary source",
            "search_depth": "basic",
            "max_results": 4,
            "timeout": 7,
            "include_answer": False,
            "include_raw_content": False,
        }
    ]
    assert response.hits == (
        SearchHit(
            title="Planet facts",
            url="https://example.org/earth",
            snippet="Earth is the third planet.",
            raw_content=None,
            relevance_score=0.87,
            published_date="2025-01-02",
        ),
    )
    assert "fake-key-not-a-credential" not in repr(settings)


@pytest.mark.parametrize(
    ("error", "category", "retryable"),
    [
        (TavilyTimeoutError(1), "timeout", True),
        (TimeoutError("timeout"), "timeout", True),
        (UsageLimitExceededError("secret response details"), "rate_limited", False),
        (BadRequestError("request body echoed here"), "permanent_api_error", False),
        (
            requests.exceptions.ConnectionError("private connection detail"),
            "transient_error",
            True,
        ),
    ],
)
def test_tavily_errors_are_sanitized_and_classified(
    error: Exception,
    category: str,
    retryable: bool,
) -> None:
    client = FakeTavilyClient(error=error)
    provider = TavilySearchProvider(
        SearchSettings(provider="tavily", tavily_api_key="fake-key"),
        client=client,
    )

    with pytest.raises(SearchProviderError) as raised:
        provider.search(make_request())

    assert raised.value.category == category
    assert raised.value.retryable is retryable
    assert "secret response details" not in str(raised.value)
    assert "private connection detail" not in str(raised.value)
    assert len(client.calls) == 1


def test_tavily_invalid_payload_is_reported_as_invalid_response() -> None:
    provider = TavilySearchProvider(
        SearchSettings(provider="tavily", tavily_api_key="fake-key"),
        client=FakeTavilyClient({"results": "not-a-list"}),
    )

    with pytest.raises(SearchProviderError) as raised:
        provider.search(make_request())

    assert raised.value.category == "invalid_response"


def test_mock_search_provider_returns_deterministic_hits_without_api_usage() -> None:
    hit = SearchHit(
        title="Sample",
        url="https://example.org",
        snippet="Provider-returned snippet.",
    )
    provider = MockSearchProvider(
        {
            make_request().query: [SearchResponse((hit,))],
        }
    )

    first = provider.search(make_request())
    second = provider.search(make_request())

    assert first.hits == (hit,)
    assert second.hits == ()
    assert provider.uses_api is False
    assert len(provider.calls) == 2


def test_search_provider_registry_is_explicit_and_extensible() -> None:
    settings = SearchSettings(provider="mock")
    register_search_provider(
        "unit-test-search-provider",
        lambda _settings: MockSearchProvider(),
    )

    assert isinstance(
        create_search_provider("unit-test-search-provider", settings),
        MockSearchProvider,
    )
    with pytest.raises(ValueError, match="Unsupported search provider"):
        create_search_provider("unregistered-provider", settings)


def test_search_configuration_is_independent_and_validated() -> None:
    settings = SearchSettings.from_env(
        {
            "SEARCH_PROVIDER": "mock",
            "SEARCH_DEPTH": "advanced",
            "SEARCH_MAX_RESULTS": "8",
            "SEARCH_TIMEOUT_SECONDS": "3",
            "SEARCH_MAX_ATTEMPTS": "2",
            "SEARCH_TOTAL_TIMEOUT_SECONDS": "20",
            "SEARCH_MAX_QUERIES_PER_CLAIM": "3",
        }
    )

    assert settings.provider == "mock"
    assert settings.search_depth == "advanced"
    assert settings.max_results == 8
    assert settings.max_attempts == 2
    with pytest.raises(SearchConfigurationError, match="TAVILY_API_KEY"):
        SearchSettings.from_env({"SEARCH_PROVIDER": "tavily"})
    with pytest.raises(SearchConfigurationError, match="SEARCH_DEPTH"):
        SearchSettings(provider="mock", search_depth="invalid")
