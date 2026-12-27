"""Tavily search integration with bounded, sanitized provider behavior."""

from __future__ import annotations

import math
from typing import Any

import requests
from tavily import TavilyClient
from tavily.errors import (
    BadRequestError,
    ForbiddenError,
    InvalidAPIKeyError,
    MissingAPIKeyError,
    TimeoutError as TavilyTimeoutError,
    UsageLimitExceededError,
)

from core.search_config import SearchSettings
from providers.search_base import (
    SearchProvider,
    SearchProviderError,
    SearchHit,
    SearchRequest,
    SearchResponse,
)


class TavilySearchProvider(SearchProvider):
    name = "tavily"
    uses_api = True

    def __init__(
        self,
        settings: SearchSettings,
        *,
        client: Any | None = None,
    ) -> None:
        if not settings.tavily_api_key and client is None:
            raise ValueError("Tavily credentials are required.")
        self._client = client or TavilyClient(api_key=settings.tavily_api_key)

    def search(self, request: SearchRequest) -> SearchResponse:
        try:
            payload = self._client.search(
                query=request.query,
                search_depth=request.search_depth,
                max_results=request.max_results,
                timeout=request.timeout_seconds,
                include_answer=False,
                include_raw_content=False,
            )
        except TimeoutError as exc:
            raise SearchProviderError("timeout", retryable=True) from exc
        except TavilyTimeoutError as exc:
            raise SearchProviderError("timeout", retryable=True) from exc
        except requests.exceptions.Timeout as exc:
            raise SearchProviderError("timeout", retryable=True) from exc
        except requests.exceptions.ConnectionError as exc:
            raise SearchProviderError("transient_error", retryable=True) from exc
        except UsageLimitExceededError as exc:
            raise SearchProviderError(
                "rate_limited",
                status_code=429,
            ) from exc
        except (
            BadRequestError,
            ForbiddenError,
            InvalidAPIKeyError,
            MissingAPIKeyError,
        ) as exc:
            raise SearchProviderError("permanent_api_error") from exc
        except requests.exceptions.HTTPError as exc:
            response = exc.response
            status_code = (
                response.status_code
                if response is not None
                else None
            )
            if status_code == 429:
                raise SearchProviderError(
                    "rate_limited",
                    status_code=status_code,
                ) from exc
            if status_code is not None and status_code >= 500:
                raise SearchProviderError(
                    "transient_error",
                    status_code=status_code,
                    retryable=True,
                ) from exc
            raise SearchProviderError(
                "permanent_api_error",
                status_code=status_code,
            ) from exc
        except requests.exceptions.JSONDecodeError as exc:
            raise SearchProviderError("invalid_response") from exc
        except requests.exceptions.RequestException as exc:
            raise SearchProviderError("transient_error", retryable=True) from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            raise SearchProviderError("invalid_response")

        hits: list[SearchHit] = []
        for item in payload["results"]:
            if not isinstance(item, dict):
                raise SearchProviderError("invalid_response")
            score = item.get("score")
            score_value = (
                float(score)
                if isinstance(score, (int, float))
                and not isinstance(score, bool)
                and math.isfinite(float(score))
                else None
            )
            content = item.get("content")
            raw_content = item.get("raw_content")
            hits.append(
                SearchHit(
                    title=item.get("title")
                    if isinstance(item.get("title"), str)
                    else None,
                    url=item.get("url") if isinstance(item.get("url"), str) else None,
                    snippet=content if isinstance(content, str) else None,
                    raw_content=(
                        raw_content if isinstance(raw_content, str) else None
                    ),
                    relevance_score=score_value,
                    published_date=(
                        item.get("published_date")
                        if isinstance(item.get("published_date"), str)
                        else None
                    ),
                )
            )
        return SearchResponse(tuple(hits))
