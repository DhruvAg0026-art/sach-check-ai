"""Deterministic conflict classification; no source-count majority voting."""

from __future__ import annotations

import itertools
import re
import unicodedata
from collections.abc import Sequence

from schemas.claim import ExtractedClaim
from schemas.evidence import StandaloneClaim
from schemas.credibility import (
    CredibilityTier,
    IndependenceStatus,
    RegistryMatchStatus,
    TemporalApplicabilityStatus,
)
from schemas.verification import (
    ConflictAssessment,
    ConflictCategory,
    EvidenceRelationship,
    ProvisionalVerdict,
    VerifiedEvidenceJudgment,
)

ClaimLike = ExtractedClaim | StandaloneClaim


def classify_conflicts(
    claim: ClaimLike,
    judgments: Sequence[VerifiedEvidenceJudgment],
    independence_statuses: dict[str, IndependenceStatus],
) -> list[ConflictAssessment]:
    usable = [
        item
        for item in judgments
        if item.citation.suitable_for_verdict
        and item.citation.status.value == "grounded"
    ]
    conflicts: list[ConflictAssessment] = []

    for first, second in itertools.combinations(usable, 2):
        first_source = first.source_assessment.upstream_evidence
        second_source = second.source_assessment.upstream_evidence
        temporal_mismatch = (
            _different_values(
                first_source.effective_date,
                second_source.effective_date,
            )
            or _different_values(
                first_source.expiration_date,
                second_source.expiration_date,
            )
            or _different_values(
                first_source.policy_version,
                second_source.policy_version,
            )
        )
        jurisdiction_mismatch = bool(
            claim.location_scope
            and _different_values(
                first_source.applicable_jurisdiction,
                second_source.applicable_jurisdiction,
            )
        )
        applicability_mismatch = bool(
            claim.applicability_qualifiers
            and _different_values(
                first_source.source_relationship,
                second_source.source_relationship,
            )
        )
        scope_mismatch = (
            temporal_mismatch or jurisdiction_mismatch or applicability_mismatch
        )
        same_origin_status = _shared_origin_status(
            first,
            second,
            independence_statuses,
        )
        if same_origin_status in {
            IndependenceStatus.CONFIRMED_DUPLICATE,
            IndependenceStatus.SAME_PUBLISHER,
            IndependenceStatus.POSSIBLE_SHARED_ORIGIN,
        }:
            conflicts.append(
                ConflictAssessment(
                    category=ConflictCategory.DUPLICATE_OR_SYNDICATED,
                    evidence_ids=[first.evidence_id, second.evidence_id],
                    description=(
                        "These evidence records may share a document or publisher "
                        "origin; they are not counted as independent confirmation."
                    ),
                    resolution="not_independent_confirmation",
                    resolution_basis=[same_origin_status.value],
                )
            )

        if temporal_mismatch:
            conflicts.append(
                ConflictAssessment(
                    category=ConflictCategory.TEMPORAL,
                    evidence_ids=[first.evidence_id, second.evidence_id],
                    description=(
                        "Evidence metadata refers to different effective, expiry, "
                        "or policy-version scopes."
                    ),
                    resolution="context_mismatch_not_resolved",
                    resolution_basis=[
                        "Dates and policy versions are preserved as metadata; "
                        "neither source is silently preferred."
                    ],
                )
            )

        if jurisdiction_mismatch:
            conflicts.append(
                ConflictAssessment(
                    category=ConflictCategory.JURISDICTIONAL,
                    evidence_ids=[first.evidence_id, second.evidence_id],
                    description=(
                        "Evidence carries different geographic applicability labels "
                        "for a claim with a location scope."
                    ),
                    resolution="context_mismatch_not_resolved",
                    resolution_basis=[claim.location_scope],
                )
            )

        if applicability_mismatch:
            conflicts.append(
                ConflictAssessment(
                    category=ConflictCategory.APPLICABILITY,
                    evidence_ids=[first.evidence_id, second.evidence_id],
                    description=(
                        "The records have different source-relationship or "
                        "applicability labels; the claim conditions need review."
                    ),
                    resolution="context_mismatch_not_resolved",
                    resolution_basis=list(claim.applicability_qualifiers),
                )
            )

        if (
            not scope_mismatch
            and _different_numeric_values(
                first.citation.cited_passage or "",
                second.citation.cited_passage or "",
            )
        ):
            conflicts.append(
                ConflictAssessment(
                    category=ConflictCategory.QUANTITATIVE,
                    evidence_ids=[first.evidence_id, second.evidence_id],
                    description=(
                        "Grounded passages contain different numeric values; "
                        "units, dates, and applicability must be compared."
                    ),
                    resolution="unresolved",
                )
            )

        if (
            not scope_mismatch
            and (
            first.relationship
            in {EvidenceRelationship.SUPPORTS, EvidenceRelationship.PARTIALLY_SUPPORTS}
            and second.relationship is EvidenceRelationship.CONTRADICTS
            or second.relationship
            in {EvidenceRelationship.SUPPORTS, EvidenceRelationship.PARTIALLY_SUPPORTS}
            and first.relationship is EvidenceRelationship.CONTRADICTS
            )
        ):
            conflicts.append(
                ConflictAssessment(
                    category=ConflictCategory.DIRECT,
                    evidence_ids=[first.evidence_id, second.evidence_id],
                    description=(
                        "Validated passages received opposing semantic relationship "
                        "judgments. This is an evidence conflict, not a resolved "
                        "factual verdict."
                    ),
                    resolution="unresolved",
                    resolution_basis=[
                        "No vote or source-count majority was used."
                    ],
                )
            )

    for item in usable:
        if item.citation.source_content_type == "search_snippet":
            conflicts.append(
                ConflictAssessment(
                    category=ConflictCategory.INCOMPLETE_CONTEXT,
                    evidence_ids=[item.evidence_id],
                    description=(
                        "The citation is grounded only in a provider search snippet, "
                        "not an authenticated original-page passage."
                    ),
                    resolution="incomplete_context",
                )
            )
        temporal_status = item.source_assessment.temporal_applicability.status
        if temporal_status in {
            TemporalApplicabilityStatus.POSSIBLE_STALE,
            TemporalApplicabilityStatus.POSSIBLE_SCOPE_MISMATCH,
        }:
            conflicts.append(
                ConflictAssessment(
                    category=ConflictCategory.TEMPORAL,
                    evidence_ids=[item.evidence_id],
                    description=(
                        "Source timing or applicability has an upstream review flag."
                    ),
                    resolution="needs_context_review",
                    resolution_basis=[
                        reason
                        for reason in item.source_assessment.temporal_applicability.reasons
                    ],
                )
            )

    return _deduplicate_conflicts(conflicts)


def provisional_verdict(
    judgments: Sequence[VerifiedEvidenceJudgment],
    conflicts: Sequence[ConflictAssessment],
    *,
    not_fact_checkable: bool = False,
) -> ProvisionalVerdict:
    if not_fact_checkable:
        return ProvisionalVerdict.NOT_FACT_CHECKABLE
    valid_relationships = {
        item.relationship
        for item in judgments
        if item.citation.suitable_for_verdict
        and item.citation.status.value == "grounded"
    }
    if any(item.category is ConflictCategory.DIRECT for item in conflicts):
        return ProvisionalVerdict.CONFLICTING
    if any(item.category is ConflictCategory.QUANTITATIVE for item in conflicts):
        return ProvisionalVerdict.CONFLICTING
    if any(
        item.category
        in {
            ConflictCategory.TEMPORAL,
            ConflictCategory.JURISDICTIONAL,
            ConflictCategory.APPLICABILITY,
        }
        for item in conflicts
    ) or EvidenceRelationship.CONTEXTUAL_MISMATCH in valid_relationships:
        return ProvisionalVerdict.CONTEXT_DEPENDENT
    supports = bool(
        valid_relationships
        & {
            EvidenceRelationship.SUPPORTS,
            EvidenceRelationship.PARTIALLY_SUPPORTS,
        }
    )
    contradicts = EvidenceRelationship.CONTRADICTS in valid_relationships
    if supports and contradicts:
        return ProvisionalVerdict.CONFLICTING
    if supports:
        return ProvisionalVerdict.SUPPORTED
    if contradicts:
        return ProvisionalVerdict.CONTRADICTED
    return ProvisionalVerdict.UNVERIFIABLE


def valid_authenticated_excerpt(evidence) -> bool:
    """Direct-source excerpts require their own provenance and integrity checks."""
    from hashlib import sha256
    import re
    from urllib.parse import urlsplit
    page_hash = evidence.original_page_sha256 or ""
    start, end = evidence.original_page_start, evidence.original_page_end
    text = evidence.raw_content or ""
    try:
        url = urlsplit(evidence.original_url)
        safe_url = (url.scheme == "https" and bool(url.hostname)
                    and not url.username and not url.password and url.port in (None, 443))
    except ValueError:
        return False
    return bool(
        evidence.source_content_origin == "authenticated_page"
        and evidence.source_content_type == "authenticated_page_excerpt"
        and evidence.search_provider == "authenticated_primary_page"
        and evidence.verification_method == "tls_direct_human_review_v1"
        and re.fullmatch(r"capture:[a-f0-9]{64};review:[a-f0-9]{64}", evidence.verification_provenance or "")
        and re.fullmatch(r"[a-f0-9]{64}", page_hash)
        and evidence.content_sha256 == sha256(text.encode("utf-8")).hexdigest()
        and start is not None and end is not None and end - start == len(text)
        and text.strip() and safe_url
    )


def strict_quality_gate(
    judgments: Sequence[VerifiedEvidenceJudgment],
    *,
    source_span_valid: bool,
    extraction_reviewed: bool,
    exploratory: bool,
    conflicts: Sequence[ConflictAssessment],
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if not source_span_valid:
        reasons.append("Claim source span was not independently validated.")
    if not extraction_reviewed:
        reasons.append("Upstream claim extraction has not been reviewed.")
    if exploratory:
        reasons.append("Upstream evidence retrieval was exploratory.")
    if any(
        conflict.category
        in {
            ConflictCategory.DIRECT,
            ConflictCategory.TEMPORAL,
            ConflictCategory.JURISDICTIONAL,
            ConflictCategory.APPLICABILITY,
            ConflictCategory.QUANTITATIVE,
            ConflictCategory.UNRESOLVED,
        }
        for conflict in conflicts
    ):
        reasons.append("A material evidence conflict remains unresolved.")

    usable = [
        item
        for item in judgments
        if item.citation.suitable_for_verdict
        and item.citation.status.value == "grounded"
        and item.relationship
        in {
            EvidenceRelationship.SUPPORTS,
            EvidenceRelationship.CONTRADICTS,
        }
    ]
    if not usable:
        reasons.append("No exact, integrity-checked citation supports a direct judgment.")
    for item in usable:
        assessment = item.source_assessment
        evidence = assessment.upstream_evidence
        if assessment.credibility_tier is not CredibilityTier.STRONG_SOURCE_CANDIDATE:
            reasons.append(f"{item.evidence_id}: source-quality tier is not strong.")
        if (
            assessment.registry_match.status
            is not RegistryMatchStatus.MATCHED_REVIEWED
        ):
            reasons.append(
                f"{item.evidence_id}: publisher identity is not a reviewed registry match."
            )
        if not (
            evidence.original_source_verified
            and evidence.verification_authorized
            and evidence.verification_method
            and evidence.verification_provenance
            and evidence.raw_content
            and (evidence.source_content_origin == "search_provider"
                 or valid_authenticated_excerpt(evidence))
        ):
            reasons.append(
                f"{item.evidence_id}: authorized original-source provenance is incomplete."
            )
        if evidence.source_relationship not in {"primary", "primary_source"}:
            reasons.append(
                f"{item.evidence_id}: primary-source relationship is not established."
            )
        if assessment.temporal_applicability.status in {
            TemporalApplicabilityStatus.POSSIBLE_STALE,
            TemporalApplicabilityStatus.POSSIBLE_SCOPE_MISMATCH,
        }:
            reasons.append(
                f"{item.evidence_id}: temporal applicability needs review."
            )
    return not reasons, list(dict.fromkeys(reasons))


def _shared_origin_status(
    first: VerifiedEvidenceJudgment,
    second: VerifiedEvidenceJudgment,
    independence_statuses: dict[str, IndependenceStatus],
) -> IndependenceStatus | None:
    if (
        first.source_assessment.independence_group_id
        != second.source_assessment.independence_group_id
    ):
        return None
    return independence_statuses.get(first.evidence_id) or independence_statuses.get(
        second.evidence_id
    )


def _different_values(first: str | None, second: str | None) -> bool:
    return bool(first and second and _normalize(first) != _normalize(second))


def _different_numeric_values(first: str, second: str) -> bool:
    return _quantities(first) != _quantities(second) and bool(
        _quantities(first) and _quantities(second)
    )


def _quantities(value: str) -> set[tuple[str, str]]:
    normalized = unicodedata.normalize("NFKC", value)
    units = {
        "%",
        "percent",
        "km",
        "kilometer",
        "kilometers",
        "kilometre",
        "kilometres",
        "m",
        "meter",
        "meters",
        "metre",
        "metres",
        "cm",
        "mm",
        "kg",
        "g",
        "lb",
        "lbs",
        "mile",
        "miles",
        "year",
        "years",
        "day",
        "days",
        "month",
        "months",
        "degree",
        "degrees",
        "celsius",
        "fahrenheit",
        "usd",
        "rupees",
        "rupee",
        "lakh",
        "crore",
        "million",
        "billion",
        "trillion",
        "वर्ष",
        "साल",
        "दिन",
        "महीने",
        "किलोमीटर",
        "किलोग्राम",
        "प्रतिशत",
    }
    results: set[tuple[str, str]] = set()
    pattern = re.compile(
        r"(?<!\w)([\d,]+(?:\.\d+)?)(?:\s+([^\W\d_]+|%))?",
        re.UNICODE,
    )
    for match in pattern.finditer(normalized):
        number = "".join(
            str(unicodedata.digit(char)) if char.isdigit() else char
            for char in match.group(1)
        ).replace(",", "")
        unit = (match.group(2) or "").casefold()
        results.add((number, unit if unit in units else ""))
    return results


def _normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _deduplicate_conflicts(
    conflicts: Sequence[ConflictAssessment],
) -> list[ConflictAssessment]:
    unique: dict[tuple[str, tuple[str, ...], str], ConflictAssessment] = {}
    for conflict in conflicts:
        key = (
            conflict.category.value,
            tuple(sorted(conflict.evidence_ids)),
            conflict.description,
        )
        unique.setdefault(key, conflict)
    return list(unique.values())
