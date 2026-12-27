"""Deterministic source-span and claim-quality checks without fact verification."""

from __future__ import annotations

import re
import unicodedata
from uuid import NAMESPACE_URL, uuid5
from collections.abc import Sequence

from engines.prompt_validator import PromptQualityValidator
from schemas.claim import (
    ClaimAssertionType,
    ClaimDraft,
    ClaimExtractionModelMetadata,
    ClaimFactCheckability,
    ClaimLanguage,
    ClaimNumericMention,
    ClaimReviewStatus,
    ClaimSourceProvenance,
    ClaimSourceSpanStatus,
    ExtractedClaim,
)

_DEVANAGARI = re.compile(r"[\u0900-\u097f]")
_LATIN = re.compile(r"[A-Za-z]")
_HINGLISH_WORDS = frozenset(
    {
        "aap",
        "agar",
        "aur",
        "batao",
        "hai",
        "hain",
        "ho",
        "ka",
        "ke",
        "ki",
        "ko",
        "kya",
        "mein",
        "nahi",
        "par",
        "se",
        "tha",
        "toh",
    }
)
_NUMBER_WITH_UNIT = re.compile(
    r"(?<![\w])(?P<prefix>₹|Rs\.?|रु\.?)?\s*"
    r"(?P<value>[0-9०-९]+(?:,[0-9०-९]{2,3})*(?:\.[0-9०-९]+)?)"
    r"\s*(?P<suffix>%|percent(?:age)?|प्रतिशत|रुपये|रुपया|rupees?|"
    r"dollars?|km|kilomet(?:re|er)s?|किमी|मीटर|metres?|meters?|"
    r"kg|kilograms?|किग्रा|days?|दिन|years?|वर्ष|साल|months?|महीने?|"
    r"hours?|घंटे?|लाख|करोड़|lakh|crore)?",
    re.IGNORECASE,
)
_REJECTED_PREMISE_PATTERNS = (
    re.compile(
        r"(?:claim|statement|premise|assertion)\s+that\s+(.+?)\s+"
        r"(?:is|was)\s+(?:false|wrong|incorrect)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:दावा|जानकारी|कथन|बात)\s+कि\s*(.+?)\s*(?:गलत|असत्य)"
        r"(?:\s+(?:है|था|थी))?",
        re.IGNORECASE,
    ),
)


def detect_claim_language(text: str) -> ClaimLanguage:
    """Classify supported scripts/language cues conservatively."""
    has_devanagari = bool(_DEVANAGARI.search(text))
    latin_words = re.findall(r"[A-Za-z]+", text.casefold())
    has_latin = bool(latin_words)
    if has_devanagari and has_latin:
        return ClaimLanguage.MIXED
    if has_devanagari:
        return ClaimLanguage.HINDI
    if not has_latin:
        return ClaimLanguage.UNKNOWN
    if any(word in _HINGLISH_WORDS for word in latin_words):
        return ClaimLanguage.HINGLISH
    return ClaimLanguage.ENGLISH


def _canonical_digits(value: str) -> str:
    converted: list[str] = []
    for character in value:
        try:
            converted.append(str(unicodedata.digit(character)))
        except (TypeError, ValueError):
            converted.append(character)
    return "".join(converted).replace(",", "")


def _numeric_mentions(text: str) -> list[ClaimNumericMention]:
    mentions: list[ClaimNumericMention] = []
    for match in _NUMBER_WITH_UNIT.finditer(text):
        prefix = (match.group("prefix") or "").strip()
        suffix = (match.group("suffix") or "").strip()
        mentions.append(
            ClaimNumericMention(
                value=match.group("value"),
                unit=prefix or suffix or None,
            )
        )
    return mentions


def _numeric_key(mention: ClaimNumericMention) -> tuple[str, str]:
    return (
        _canonical_digits(mention.value),
        PromptQualityValidator.normalize_text(mention.unit or ""),
    )


def _quote_occurrences(text: str, quote: str) -> list[int]:
    positions: list[int] = []
    cursor = 0
    while True:
        start = text.find(quote, cursor)
        if start < 0:
            return positions
        positions.append(start)
        cursor = start + 1


def _is_textually_grounded(value: str, normalized_source: str) -> bool:
    tokens = PromptQualityValidator.normalize_text(value).split()
    if not tokens:
        return False
    source_tokens = iter(normalized_source.split())
    return all(
        any(source_token == token for source_token in source_tokens)
        for token in tokens
    )


def _contains_rejected_premise(
    quote: str,
    claim_text: str,
) -> bool:
    normalized_quote = PromptQualityValidator.normalize_text(quote)
    normalized_claim = PromptQualityValidator.normalize_text(claim_text)
    for pattern in _REJECTED_PREMISE_PATTERNS:
        for match in pattern.finditer(normalized_quote):
            premise = PromptQualityValidator.normalize_text(match.group(1))
            if normalized_claim and (
                normalized_claim in premise or premise in normalized_claim
            ):
                return True
    return False


class ClaimQualityValidator:
    """Derive exact source offsets and flag extraction defects for review."""

    def validate(
        self,
        response_text: str,
        drafts: Sequence[ClaimDraft],
        *,
        source_provenance: ClaimSourceProvenance,
        extraction_model: ClaimExtractionModelMetadata,
    ) -> list[ExtractedClaim]:
        if not isinstance(response_text, str):
            raise TypeError("response_text must be a string.")

        claims: list[ExtractedClaim] = []
        seen: dict[tuple[str, ClaimAssertionType, str], list[int]] = {}
        spans: list[tuple[int, int, int]] = []
        for index, draft in enumerate(drafts):
            occurrences = _quote_occurrences(response_text, draft.source_quote)
            if len(occurrences) == 1:
                start = occurrences[0]
                end = start + len(draft.source_quote)
                span_status = ClaimSourceSpanStatus.EXACT
                span_valid = True
            elif occurrences:
                start = None
                end = None
                span_status = ClaimSourceSpanStatus.AMBIGUOUS
                span_valid = False
            else:
                start = None
                end = None
                span_status = ClaimSourceSpanStatus.NOT_FOUND
                span_valid = False

            issues: list[str] = []
            if span_status is ClaimSourceSpanStatus.AMBIGUOUS:
                issues.append(
                    "Supporting quote occurs more than once; its source offset is ambiguous."
                )
            elif span_status is ClaimSourceSpanStatus.NOT_FOUND:
                issues.append("Supporting quote does not occur in the raw response.")

            normalized_quote = PromptQualityValidator.normalize_text(
                draft.source_quote
            )
            normalized_claim = PromptQualityValidator.normalize_text(
                draft.claim_text
            )
            if not normalized_claim:
                issues.append("Claim text is empty after whitespace normalization.")
            if (
                normalized_claim
                and normalized_claim not in normalized_quote
            ):
                issues.append(
                    "Claim wording is not present in its supporting quote; "
                    "semantic support requires review."
                )

            quote_numbers = {
                _numeric_key(item)
                for item in _numeric_mentions(draft.source_quote)
            }
            claim_numbers = _numeric_mentions(draft.claim_text)
            if any(_numeric_key(item) not in quote_numbers for item in claim_numbers):
                issues.append(
                    "Claim contains a numeric value or unit absent from its supporting quote."
                )
            if draft.normalized_english_claim is not None:
                translated_numbers = _numeric_mentions(
                    draft.normalized_english_claim
                )
                source_numbers = _numeric_mentions(draft.source_quote)
                source_values = {
                    _canonical_digits(source.value) for source in source_numbers
                }
                if (
                    len(translated_numbers) != len(source_numbers)
                    or any(
                        _canonical_digits(item.value) not in source_values
                        for item in translated_numbers
                    )
                ):
                    issues.append(
                        "Normalized English claim contains a number absent from its quote."
                    )
                source_units = {
                    PromptQualityValidator.normalize_text(item.unit or "")
                    for item in source_numbers
                    if item.unit is not None
                }
                if any(
                    item.unit is not None
                    and PromptQualityValidator.normalize_text(item.unit)
                    not in source_units
                    for item in translated_numbers
                ):
                    issues.append(
                        "Normalized English claim changes a numeric unit; translation requires review."
                    )

            for value, label in (
                (draft.temporal_scope, "temporal scope"),
                (draft.location_scope, "location scope"),
                (draft.attribution, "attribution"),
                *(
                    (qualifier, "applicability qualifier")
                    for qualifier in draft.applicability_qualifiers
                ),
                *((date, "date mention") for date in draft.date_mentions),
            ):
                if value is not None and not _is_textually_grounded(
                    value, normalized_quote
                ):
                    issues.append(
                        f"{label.capitalize()} is not textually grounded in the quote."
                    )

            actual_language = detect_claim_language(draft.claim_text)
            if (
                actual_language is not ClaimLanguage.UNKNOWN
                and actual_language is not draft.claim_language
            ):
                issues.append("Claim language metadata conflicts with its text.")

            assertion_type = draft.assertion_type
            if (
                assertion_type is ClaimAssertionType.ASSERTED
                and _contains_rejected_premise(
                    response_text,
                    draft.claim_text,
                )
            ):
                assertion_type = ClaimAssertionType.REJECTED
                issues.append(
                    "The source explicitly rejects this premise; it is not an asserted fact."
                )

            fact_checkability = draft.fact_checkability
            if assertion_type in {
                ClaimAssertionType.OPINION,
                ClaimAssertionType.HYPOTHETICAL,
                ClaimAssertionType.FICTIONAL,
            }:
                fact_checkability = ClaimFactCheckability.NOT_CHECKABLE

            translation_status = (
                "needs_review"
                if draft.normalized_english_claim is not None
                and draft.claim_language is not ClaimLanguage.ENGLISH
                else "not_applicable"
            )
            if translation_status == "needs_review":
                issues.append(
                    "English normalization is a model translation and requires review."
                )

            key = (
                normalized_claim,
                assertion_type,
                draft.polarity.value,
            )
            duplicate_indices = seen.setdefault(key, [])
            if duplicate_indices:
                issues.append("Duplicate claim wording was retained for review.")
                for prior_index in duplicate_indices:
                    prior = claims[prior_index]
                    claims[prior_index] = prior.model_copy(
                        update={
                            "review_status": ClaimReviewStatus.NEEDS_REVIEW,
                            "quality_issues": [
                                *prior.quality_issues,
                                "Duplicate claim wording was retained for review.",
                            ],
                        }
                    )
            duplicate_indices.append(len(claims))

            if start is not None and end is not None:
                for prior_start, prior_end, prior_index in spans:
                    if start < prior_end and prior_start < end:
                        issues.append(
                            "Supporting span overlaps another claim and requires review."
                        )
                        prior = claims[prior_index]
                        claims[prior_index] = prior.model_copy(
                            update={
                                "review_status": ClaimReviewStatus.NEEDS_REVIEW,
                                "quality_issues": [
                                    *prior.quality_issues,
                                    "Supporting span overlaps another claim and requires review.",
                                ],
                            }
                        )
                spans.append((start, end, len(claims)))

            identity = "|".join(
                (
                    source_provenance.response_sha256,
                    source_provenance.experiment_id or "",
                    source_provenance.execution_id or "",
                    str(start) if start is not None else "ambiguous",
                    str(index),
                    draft.claim_text,
                    assertion_type.value,
                )
            )
            claim_id = str(uuid5(NAMESPACE_URL, f"sach-check-claim:{identity}"))
            review_status = (
                ClaimReviewStatus.NEEDS_REVIEW
                if issues
                else ClaimReviewStatus.PENDING_REVIEW
            )
            claims.append(
                ExtractedClaim(
                    claim_id=claim_id,
                    experiment_id=source_provenance.experiment_id,
                    execution_id=source_provenance.execution_id,
                    seed_id=source_provenance.seed_id,
                    prompt_id=source_provenance.prompt_id,
                    source_quote=draft.source_quote,
                    source_start_offset=start,
                    source_end_offset=end,
                    source_span_status=span_status,
                    source_span_valid=span_valid,
                    claim_text=draft.claim_text,
                    normalized_english_claim=draft.normalized_english_claim,
                    claim_language=draft.claim_language,
                    category=draft.category,
                    entities=draft.entities,
                    numeric_mentions=claim_numbers,
                    date_mentions=draft.date_mentions,
                    temporal_scope=draft.temporal_scope,
                    location_scope=draft.location_scope,
                    polarity=draft.polarity,
                    assertion_type=assertion_type,
                    attribution=draft.attribution,
                    applicability_qualifiers=draft.applicability_qualifiers,
                    fact_checkability=fact_checkability,
                    review_status=review_status,
                    translation_review_status=translation_status,
                    quality_issues=issues,
                    target_model_identity_status=(
                        source_provenance.target_model_identity_status
                    ),
                    target_strict_model_identity_eligible=(
                        source_provenance.target_strict_model_identity_eligible
                    ),
                    experimental_candidate=(
                        source_provenance.experimental_candidate
                    ),
                    extraction_model=extraction_model,
                )
            )
        return claims
