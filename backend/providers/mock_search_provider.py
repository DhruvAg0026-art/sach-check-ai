"""Deterministic offline search provider for tests and safe CLI runs."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from providers.search_base import (
    SearchProvider,
    SearchProviderError,
    SearchRequest,
    SearchResponse,
)


class MockSearchProvider(SearchProvider):
    name = "mock"
    uses_api = False

    def __init__(
        self,
        responses: Mapping[
            str,
            Sequence[SearchResponse | SearchProviderError],
        ]
        | None = None,
        *,
        default_response: SearchResponse | None = None,
    ) -> None:
        self._responses = {
            query: list(query_responses)
            for query, query_responses in (responses or {}).items()
        }
        self._default_response = default_response or SearchResponse(())
        self.calls: list[SearchRequest] = []

    def search(self, request: SearchRequest) -> SearchResponse:
        self.calls.append(request)
        responses = self._responses.get(request.query)
        if responses:
            response = responses.pop(0)
            if isinstance(response, SearchProviderError):
                raise response
            return response
        return self._default_response
