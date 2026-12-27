"""Deterministic validation of claim spans and model-returned citations."""

from __future__ import annotations

import hashlib
import re
import unicodedata

from schemas.claim import ExtractedClaim
from schemas.evidence import StandaloneClaim
from schemas.credibility import EvidenceRecordInput
from schemas.verification import (
    CitationStatus,
    CitationValidation,
    SourceSpanGroundingStatus,
)

ClaimLike = ExtractedClaim | StandaloneClaim


def validate_claim_source_span(
    claim: ClaimLike,
    source_text: str | None,
) -> SourceSpanGroundingStatus:
    if isinstance(claim, StandaloneClaim):
        return SourceSpanGroundingStatus.NOT_APPLICABLE
    if not claim.source_span_valid:
        return SourceSpanGroundingStatus.INVALID
    if source_text is None:
        return SourceSpanGroundingStatus.UNKNOWN
    start = claim.source_start_offset
    end = claim.source_end_offset
    raw_span = claim.source_raw_span
    if start is None or end is None or raw_span is None or end <= start:
        return SourceSpanGroundingStatus.INVALID
    if end > len(source_text) or source_text[start:end] != raw_span:
        return SourceSpanGroundingStatus.INVALID
    return SourceSpanGroundingStatus.VALID


def evidence_text(evidence: EvidenceRecordInput) -> tuple[str | None, str]:
    if evidence.raw_content:
        return evidence.raw_content, evidence.source_content_type
    if evidence.search_snippet:
        return evidence.search_snippet, "search_snippet"
    return None, "unavailable"


def validate_citation(
    claim: ClaimLike,
    evidence: EvidenceRecordInput,
    cited_passage: str | None,
) -> CitationValidation:
    text, content_type = evidence_text(evidence)
    if not cited_passage:
        return CitationValidation(
            status=CitationStatus.MISSING,
            source_content_type=content_type,
            source_content_origin=evidence.source_content_origin,
            source_content_sha256=_digest(text) if text is not None else None,
        )
    if text is None:
        return CitationValidation(
            status=CitationStatus.NOT_FOUND,
            cited_passage=cited_passage,
            source_content_type=content_type,
            source_content_origin=evidence.source_content_origin,
            integrity_issues=["source_content_unavailable"],
        )

    positions = _find_occurrences(text, cited_passage)
    if not positions:
        return CitationValidation(
            status=CitationStatus.NOT_FOUND,
            cited_passage=cited_passage,
            source_content_type=content_type,
            source_content_origin=evidence.source_content_origin,
            source_content_sha256=_digest(text),
            integrity_issues=["quoted_passage_not_an_exact_source_substring"],
        )
    if len(positions) > 1:
        return CitationValidation(
            status=CitationStatus.AMBIGUOUS,
            cited_passage=cited_passage,
            source_content_type=content_type,
            source_content_origin=evidence.source_content_origin,
            source_content_sha256=_digest(text),
            integrity_issues=["quoted_passage_has_multiple_source_offsets"],
        )

    start = positions[0]
    end = start + len(cited_passage)
    issues = _integrity_issues(claim, cited_passage)
    return CitationValidation(
        status=CitationStatus.GROUNDED,
        cited_passage=cited_passage,
        source_start_offset=start,
        source_end_offset=end,
        source_content_type=content_type,
        source_content_origin=evidence.source_content_origin,
        source_content_sha256=_digest(text),
        integrity_issues=issues,
        suitable_for_verdict=not issues and content_type != "unavailable",
    )


def _integrity_issues(claim: ClaimLike, quote: str) -> list[str]:
    normalized_quote = _normalize_text(quote)
    issues: list[str] = []
    for mention in claim.numeric_mentions:
        value = _normalize_number(mention.value)
        if not value or value not in _number_tokens(normalized_quote):
            issues.append("claim_number_omitted_or_changed")
            continue
        if mention.unit and _normalize_text(mention.unit) not in normalized_quote:
            issues.append("claim_unit_omitted_or_changed")

    for date_mention in claim.date_mentions:
        if _normalize_text(date_mention) not in normalized_quote:
            issues.append("claim_date_omitted_or_changed")

    if claim.location_scope and _normalize_text(claim.location_scope) not in normalized_quote:
        issues.append("claim_location_scope_not_in_citation")
    for qualifier in claim.applicability_qualifiers:
        if _normalize_text(qualifier) not in normalized_quote:
            issues.append("claim_applicability_qualifier_not_in_citation")
    return list(dict.fromkeys(issues))


def _find_occurrences(text: str, value: str) -> list[int]:
    positions: list[int] = []
    start = 0
    while True:
        position = text.find(value, start)
        if position < 0:
            return positions
        positions.append(position)
        start = position + 1


def _number_tokens(value: str) -> set[str]:
    return {
        _normalize_number(match)
        for match in re.findall(r"(?<!\w)[\d,]+(?:\.\d+)?(?!\w)", value)
    }


def _normalize_number(value: str) -> str:
    translated = "".join(
        str(unicodedata.digit(char)) if char.isdigit() else char
        for char in value
    )
    return translated.replace(",", "").strip()


def _normalize_text(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _digest(value: str | None) -> str | None:
    if value is None:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
