"""Provider-independent search contract and sanitized result types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


SearchErrorCategory = Literal[
    "timeout",
    "rate_limited",
    "transient_error",
    "permanent_api_error",
    "invalid_response",
]


@dataclass(frozen=True)
class SearchRequest:
    query: str
    search_depth: str
    max_results: int
    timeout_seconds: float


@dataclass(frozen=True)
class SearchHit:
    title: str | None
    url: str | None
    snippet: str | None
    raw_content: str | None = None
    relevance_score: float | None = None
    published_date: str | None = None


@dataclass(frozen=True)
class SearchResponse:
    hits: tuple[SearchHit, ...]


class SearchProviderError(RuntimeError):
    """A search failure containing only safe, structured diagnostics."""

    def __init__(
        self,
        category: SearchErrorCategory,
        *,
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        self.category = category
        self.status_code = status_code
        self.retryable = retryable
        super().__init__(category.replace("_", " "))


class SearchProvider(ABC):
    """Interface implemented by Tavily and offline deterministic providers."""

    name: str
    uses_api: bool

    @abstractmethod
    def search(self, request: SearchRequest) -> SearchResponse:
        """Return provider metadata without assessing evidence truth."""
