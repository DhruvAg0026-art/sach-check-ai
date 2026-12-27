"""Deterministic, bounded search query generation from individual claims."""

from __future__ import annotations

import re
from uuid import NAMESPACE_URL, uuid5

from schemas.claim import ClaimLanguage, ExtractedClaim
from schemas.evidence import SearchIntent, SearchQuery, StandaloneClaim

_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
_INDIAN_PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
_AADHAAR_LIKE = re.compile(r"(?<!\d)\d{12}(?!\d)")
_MAX_QUERY_LENGTH = 256

ClaimInput = ExtractedClaim | StandaloneClaim


class SearchQueryGenerator:
    """Create distinct neutral, primary-source, and counterevidence searches."""

    def generate(
        self,
        claim: ClaimInput,
        *,
        max_queries: int = 3,
    ) -> list[SearchQuery]:
        if (
            not isinstance(max_queries, int)
            or isinstance(max_queries, bool)
            or max_queries < 1
        ):
            raise ValueError("max_queries must be a positive integer.")

        original, original_fields = self._compose_claim(claim, claim.claim_text)
        if not original:
            return []
        normalized = claim.normalized_english_claim
        normalized_query = original
        normalized_language = claim.claim_language
        normalized_fields = original_fields
        if normalized and normalized.strip():
            normalized_query, normalized_fields = self._compose_claim(
                claim,
                normalized,
            )
            normalized_language = ClaimLanguage.ENGLISH

        primary_term, counter_term = self._intent_terms(claim.claim_language)
        candidates = [
            (
                original,
                SearchIntent.NEUTRAL,
                claim.claim_language,
                original_fields,
            ),
            (
                self._with_suffix(normalized_query, primary_term),
                SearchIntent.PRIMARY_SOURCE,
                normalized_language,
                normalized_fields,
            ),
            (
                self._with_suffix(original, counter_term),
                SearchIntent.COUNTEREVIDENCE,
                claim.claim_language,
                original_fields,
            ),
        ]

        queries: list[SearchQuery] = []
        seen_texts: set[str] = set()
        for text, intent, language, fields in candidates:
            bounded = self._bound(text)
            key = bounded.casefold()
            if not bounded or key in seen_texts:
                continue
            seen_texts.add(key)
            query_id = str(
                uuid5(
                    NAMESPACE_URL,
                    f"sach-check-search-query:{claim.claim_id}:{intent.value}:{bounded}",
                )
            )
            queries.append(
                SearchQuery(
                    query_id=query_id,
                    claim_id=claim.claim_id,
                    query=bounded,
                    intent=intent,
                    language=language,
                    included_fields=fields,
                )
            )
            if len(queries) >= max_queries:
                break
        return queries

    def _compose_claim(
        self,
        claim: ClaimInput,
        primary_text: str,
    ) -> tuple[str, list[str]]:
        base = self._sanitize(primary_text)
        fields = ["claim_text"]
        extras: list[tuple[str, str]] = []
        extras.extend(("entities", value) for value in claim.entities)
        extras.extend(("date_mentions", value) for value in claim.date_mentions)
        extras.extend(
            ("temporal_scope", value)
            for value in [claim.temporal_scope]
            if value
        )
        extras.extend(
            ("location_scope", value)
            for value in [claim.location_scope]
            if value
        )
        extras.extend(
            ("numeric_mentions", f"{mention.value} {mention.unit or ''}".strip())
            for mention in claim.numeric_mentions
        )
        extras.extend(
            ("applicability_qualifiers", value)
            for value in claim.applicability_qualifiers
        )
        if claim.attribution:
            extras.append(("attribution", claim.attribution))

        parts = [base] if base else []
        for field_name, raw_value in extras:
            value = self._sanitize(raw_value)
            if not value:
                continue
            fields.append(field_name)
            if value.casefold() not in " ".join(parts).casefold():
                parts.append(value)
        return " ".join(parts), list(dict.fromkeys(fields))

    @staticmethod
    def _intent_terms(language: ClaimLanguage) -> tuple[str, str]:
        if language is ClaimLanguage.HINDI:
            return "प्राथमिक स्रोत", "विपरीत साक्ष्य नवीनतम जानकारी"
        if language is ClaimLanguage.HINGLISH:
            return "primary source", "contrary evidence latest update"
        if language is ClaimLanguage.MIXED:
            return "primary source", "विपरीत साक्ष्य latest update"
        return "primary source", "counterevidence latest update"

    @staticmethod
    def _sanitize(value: str) -> str:
        return _AADHAAR_LIKE.sub(
            "",
            _INDIAN_PHONE.sub("", _EMAIL.sub("", value)),
        ).strip()

    @classmethod
    def _with_suffix(cls, text: str, suffix: str) -> str:
        return cls._sanitize(f"{text} {suffix}")

    @staticmethod
    def _bound(text: str) -> str:
        cleaned = " ".join(text.split())
        if len(cleaned) <= _MAX_QUERY_LENGTH:
            return cleaned
        truncated = cleaned[:_MAX_QUERY_LENGTH]
        if " " not in truncated:
            return truncated
        return truncated.rsplit(" ", 1)[0].strip()
