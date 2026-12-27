"""Deterministic, explainable assessment of source-quality metadata."""

from __future__ import annotations

import ipaddress
import json
import os
import re
import tempfile
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import NAMESPACE_URL, uuid5

from pydantic import ValidationError

from engines.source_independence import (
    EvidenceIndependence,
    assess_source_independence,
)
from schemas.credibility import (
    AssessmentDimension,
    CredibilityTier,
    DimensionAssessment,
    DimensionStatus,
    EvidenceCompletenessStatus,
    EvidenceRecordInput,
    EvidenceRetrievalReportInput,
    IndependenceStatus,
    RegistryEntry,
    RegistryMatchAssessment,
    RegistryMatchStatus,
    RegistryReviewStatus,
    SourceAssessmentReport,
    SourceAssessmentSummary,
    SourceCategory,
    SourceCredibilityAssessment,
    SourceIndependenceGroup,
    SourceRegistry,
    TemporalApplicabilityAssessment,
    TemporalApplicabilityStatus,
    UpstreamClaimSnapshot,
)

ASSESSMENT_RULE_VERSION = "1.0"
DEFAULT_REGISTRY_PATH = Path(__file__).resolve().parents[1] / "data" / "source_registry.json"
DEFAULT_ASSESSMENT_DIRECTORY = (
    Path(__file__).resolve().parents[1] / "generated_assessments"
)

_TRACKING_QUERY_KEYS = frozenset(
    {
        "fbclid",
        "gclid",
        "igshid",
        "mc_cid",
        "mc_eid",
        "ref",
        "ref_src",
        "yclid",
    }
)
_DOMAIN_LABEL = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$"
)
_CURRENT_SCOPE = re.compile(
    r"\b(current|currently|latest|updated|today|now|present|as of)\b"
    r"|वर्तमान|अभी|आज|नवीनतम",
    re.IGNORECASE,
)
_CURRENT_FACT_REVIEW_DAYS = 365


def load_source_registry(path: Path) -> SourceRegistry:
    """Load and validate a local registry without network access."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return SourceRegistry.model_validate(payload)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise ValueError(
            f"Cannot load source registry ({type(exc).__name__})."
        ) from exc


def load_evidence_report(path: Path) -> EvidenceRetrievalReportInput:
    """Load a saved Module 4 report, preserving versioned upstream fields."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return EvidenceRetrievalReportInput.model_validate(payload)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise ValueError(
            f"Cannot load evidence report ({type(exc).__name__})."
        ) from exc


class SourceCredibilityAssessmentEngine:
    """Assess observable source signals without assigning factual verdicts."""

    def __init__(
        self,
        registry: SourceRegistry,
        *,
        assessment_rule_version: str = ASSESSMENT_RULE_VERSION,
        output_path: Path | None = None,
    ) -> None:
        if not assessment_rule_version.strip():
            raise ValueError("assessment_rule_version must not be blank.")
        self.registry = registry
        self.assessment_rule_version = assessment_rule_version
        self.output_path = output_path

    def assess_report(
        self,
        report: EvidenceRetrievalReportInput,
        *,
        selected_claim_ids: Sequence[str] | None = None,
        assessment_time: datetime | None = None,
    ) -> SourceAssessmentReport:
        selected_results = self._select_results(report.results, selected_claim_ids)
        input_records = [
            (result, evidence)
            for result in selected_results
            for evidence in result.evidence
        ]
        records = [evidence for _, evidence in input_records]
        if len({record.evidence_id for record in records}) != len(records):
            raise ValueError("Evidence IDs must be unique within an assessment report.")

        identities = {
            record.evidence_id: resolve_source_identity(record, self.registry)
            for record in records
        }
        independence_groups, independence_by_evidence = assess_source_independence(
            records,
            identities,
        )
        assessed_at = assessment_time or datetime.now(timezone.utc)
        if assessed_at.tzinfo is None:
            raise ValueError("assessment_time must include a timezone.")
        assessed_at = assessed_at.astimezone(timezone.utc)

        assessments = [
            self._assess_one(
                result,
                evidence,
                identity=identities[evidence.evidence_id],
                independence=independence_by_evidence[evidence.evidence_id],
                assessment_time=assessed_at,
            )
            for result, evidence in input_records
        ]
        summary = self._build_summary(assessments, independence_groups)
        review_distribution = dict(
            Counter(entry.review_status.value for entry in self.registry.entries)
        )
        output = SourceAssessmentReport(
            assessment_timestamp_utc=assessed_at,
            assessment_rule_version=self.assessment_rule_version,
            upstream_retrieval_run_id=report.retrieval_run_id,
            upstream_provider_configuration=report.provider_configuration.model_dump(
                mode="json",
                exclude_none=True,
            ),
            upstream_api_attempts_used=report.api_attempts_used,
            registry_id=self.registry.registry_id,
            registry_provenance=self.registry.registry_provenance,
            registry_entry_count=len(self.registry.entries),
            registry_review_status_distribution=review_distribution,
            assessments=assessments,
            independence_groups=independence_groups,
            summary=summary,
            warnings=[
                "Registry entries are demonstrative and pending review; exact domain matches do not independently verify ownership.",
                "Provider search relevance scores are retained as upstream metadata and are not used to determine source category or credibility tier.",
                "Source-quality tiers do not estimate factual correctness; every upstream claim remains not_verified.",
            ],
        )
        if self.output_path is not None:
            self.write_report(output, self.output_path)
        return output

    @staticmethod
    def write_report(report: SourceAssessmentReport, output_path: Path) -> None:
        """Persist a UTF-8 assessment atomically without replacing the input."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=output_path.parent,
                prefix=f".{output_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(
                    report.model_dump(mode="json"),
                    temporary_file,
                    ensure_ascii=False,
                    indent=2,
                )
                temporary_file.write("\n")
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            os.replace(temporary_path, output_path)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()

    @staticmethod
    def _select_results(
        results: Sequence[Any],
        selected_claim_ids: Sequence[str] | None,
    ) -> list[Any]:
        if selected_claim_ids is None:
            return list(results)
        by_id = {result.claim_id: result for result in results}
        unknown = [
            claim_id
            for claim_id in selected_claim_ids
            if claim_id not in by_id
        ]
        if unknown:
            raise ValueError("Unknown claim ID(s): " + ", ".join(unknown))
        return [
            by_id[claim_id]
            for claim_id in dict.fromkeys(selected_claim_ids)
        ]

    def _assess_one(
        self,
        result: Any,
        evidence: EvidenceRecordInput,
        *,
        identity: RegistryMatchAssessment,
        independence: EvidenceIndependence,
        assessment_time: datetime,
    ) -> SourceCredibilityAssessment:
        claim = result.extracted_claim or result.standalone_claim
        provenance = (
            result.source_provenance.model_dump(mode="json", exclude_none=True)
            if result.source_provenance is not None
            else {}
        )
        temporal = assess_temporal_applicability(
            evidence,
            claim,
            today=assessment_time.date(),
        )
        dimensions = self._dimensions(
            evidence,
            claim,
            identity,
            independence,
            temporal,
        )
        tier, tier_reasons = self._credibility_tier(
            evidence,
            identity,
            dimensions,
        )
        extraction_review_status = (
            result.extraction_review_status
            or (claim.review_status if claim is not None else None)
        )
        experimental = (
            claim.experimental_candidate
            if claim is not None and claim.experimental_candidate is not None
            else provenance.get("experimental_candidate")
        )
        identity_status = (
            result.target_model_identity_status
            or (
                claim.target_model_identity_status
                if claim is not None
                else None
            )
            or provenance.get("target_model_identity_status")
        )
        strict_identity_eligible = (
            result.target_strict_model_identity_eligible
            if result.target_strict_model_identity_eligible is not None
            else (
                claim.target_strict_model_identity_eligible
                if claim is not None
                else None
            )
        )
        if strict_identity_eligible is None:
            strict_identity_eligible = provenance.get(
                "target_strict_model_identity_eligible"
            )

        missing_metadata = self._missing_metadata(
            evidence,
            claim,
            identity,
            temporal,
        )
        warnings = list(identity.warnings)
        if evidence.provider_relevance_score is not None:
            warnings.append(
                "The provider relevance score is metadata only and did not affect this assessment."
            )
        if result.retrieval_mode == "exploratory":
            warnings.append(
                "Upstream retrieval was exploratory; this assessment does not promote the evidence to benchmark-eligible status."
            )
        if identity_status == "mismatch" or strict_identity_eligible is False:
            warnings.append(
                "Upstream target-model identity is ineligible or mismatched; preserve that limitation."
            )
        if evidence.source_content_type == "search_snippet":
            warnings.append(
                "Provider search snippets are not verified quotations from the original page."
            )
        if evidence.source_content_origin == "local_document":
            warnings.append(
                "Locally attached source text is untrusted and has not been authenticated as the original page."
            )
        if identity.registry_review_status is RegistryReviewStatus.PENDING_REVIEW:
            warnings.append(
                "The matching registry entry is pending review and is not an independent ownership verification."
            )
        if identity.source_category is SourceCategory.UNKNOWN:
            warnings.append(
                "No registry identity matched; unknown does not mean false or untrustworthy."
            )

        return SourceCredibilityAssessment(
            assessment_id=str(
                uuid5(
                    NAMESPACE_URL,
                    f"sach-check-source-assessment:{self.assessment_rule_version}:{evidence.evidence_id}",
                )
            ),
            assessment_timestamp_utc=assessment_time,
            assessment_rule_version=self.assessment_rule_version,
            evidence_id=evidence.evidence_id,
            claim_id=evidence.claim_id,
            retrieval_run_id=evidence.retrieval_run_id,
            upstream_evidence=evidence,
            upstream_claim=claim,
            upstream_source_provenance=provenance,
            extraction_review_status=extraction_review_status,
            experimental_candidate=experimental,
            target_model_identity_status=identity_status,
            target_strict_model_identity_eligible=strict_identity_eligible,
            retrieval_mode=result.retrieval_mode,
            grounding_status=result.grounding_status,
            factual_verdict="not_verified",
            source_category=identity.source_category,
            source_category_provenance=(
                "curated_registry_match"
                if identity.matched_domain
                else "no_registry_match_identity_unknown"
            ),
            registry_match=identity,
            dimensions=dimensions,
            temporal_applicability=temporal,
            independence_group_id=independence.group_id,
            credibility_tier=tier,
            credibility_tier_reasons=tier_reasons,
            missing_metadata=missing_metadata,
            warnings=list(dict.fromkeys(warnings)),
        )

    @staticmethod
    def _dimensions(
        evidence: EvidenceRecordInput,
        claim: UpstreamClaimSnapshot | None,
        identity: RegistryMatchAssessment,
        independence: EvidenceIndependence,
        temporal: TemporalApplicabilityAssessment,
    ) -> list[DimensionAssessment]:
        claim_category = claim.category if claim is not None else None
        if identity.matched_domain:
            identity_status = (
                DimensionStatus.PARTIAL
                if identity.registry_review_status is RegistryReviewStatus.PENDING_REVIEW
                else DimensionStatus.ASSESSED
            )
            identity_reasons = [
                f"URL hostname matched registry domain {identity.matched_domain} using exact or explicitly allowed subdomain matching."
            ]
            identity_missing = ["Page-level publisher and author attribution"]
            if identity.registry_review_status is RegistryReviewStatus.PENDING_REVIEW:
                identity_reasons.append(
                    "The matching registry entry is pending review; this match is not independent proof of ownership."
                )
                identity_missing.append("Independent review of registry identity")
        else:
            identity_status = DimensionStatus.UNKNOWN
            identity_reasons = [
                "No reviewed registry identity was established from the URL hostname."
            ]
            identity_missing = [
                "Publisher identity and authority",
                "Independent source ownership review",
            ]

        dimensions: list[DimensionAssessment] = [
            DimensionAssessment(
                dimension=AssessmentDimension.PUBLISHER_IDENTITY_AUTHORITY,
                status=identity_status,
                supporting_metadata={
                    "parsed_hostname": identity.parsed_hostname,
                    "matched_domain": identity.matched_domain,
                    "registry_review_status": (
                        identity.registry_review_status.value
                        if identity.registry_review_status
                        else None
                    ),
                    "identity_signals": identity.identity_signals,
                    "unverified_identity_signals": identity.unverified_identity_signals,
                },
                reasons=identity_reasons,
                missing_information=identity_missing,
            )
        ]

        scope = {
            item.casefold()
            for item in identity.subject_matter_scope
        }
        if identity.source_category is SourceCategory.UNKNOWN:
            subject_status = DimensionStatus.UNKNOWN
            subject_reasons = [
                "No curated subject-scope metadata is available for this publisher."
            ]
            subject_missing = ["Publisher scope and page-level subject review"]
        elif claim_category and claim_category.casefold() in scope:
            subject_status = DimensionStatus.PARTIAL
            subject_reasons = [
                "The registry scope includes the claim category; this does not establish that the specific page is relevant."
            ]
            subject_missing = ["Page-level topical relevance review"]
        else:
            subject_status = DimensionStatus.UNKNOWN
            subject_reasons = [
                "Available registry scope does not provide an explicit claim-category match."
            ]
            subject_missing = ["Page-level topical relevance review"]
        dimensions.append(
            DimensionAssessment(
                dimension=AssessmentDimension.SUBJECT_MATTER_RELEVANCE,
                status=subject_status,
                supporting_metadata={
                    "claim_category": claim_category,
                    "registry_subject_matter_scope": identity.subject_matter_scope,
                },
                reasons=subject_reasons,
                missing_information=subject_missing,
            )
        )

        relation = (evidence.source_relationship or "").strip().casefold()
        if relation in {"primary", "primary_source", "secondary", "secondary_source"}:
            dimensions.append(
                DimensionAssessment(
                    dimension=AssessmentDimension.PRIMARY_SECONDARY_RELATIONSHIP,
                    status=DimensionStatus.PARTIAL,
                    supporting_metadata={"upstream_relationship_label": relation},
                    reasons=[
                        "A relationship label is present in upstream metadata but has not been independently reviewed."
                    ],
                    missing_information=["Source-page review of primary or secondary status"],
                )
            )
        else:
            dimensions.append(
                DimensionAssessment(
                    dimension=AssessmentDimension.PRIMARY_SECONDARY_RELATIONSHIP,
                    status=DimensionStatus.UNKNOWN,
                    reasons=[
                        "Domain category and search snippet do not establish whether this document is primary or secondary."
                    ],
                    missing_information=["Document type and relationship to the underlying fact"],
                )
            )

        temporal_dimension_status = {
            TemporalApplicabilityStatus.POSSIBLE_STALE: DimensionStatus.NEEDS_REVIEW,
            TemporalApplicabilityStatus.POSSIBLE_SCOPE_MISMATCH: DimensionStatus.NEEDS_REVIEW,
            TemporalApplicabilityStatus.PARTIAL: DimensionStatus.PARTIAL,
            TemporalApplicabilityStatus.KNOWN: DimensionStatus.PARTIAL,
            TemporalApplicabilityStatus.NOT_APPLICABLE: DimensionStatus.NOT_APPLICABLE,
            TemporalApplicabilityStatus.UNKNOWN: DimensionStatus.UNKNOWN,
        }[temporal.status]
        dimensions.append(
            DimensionAssessment(
                dimension=AssessmentDimension.PUBLICATION_DATE_FRESHNESS,
                status=temporal_dimension_status,
                supporting_metadata={
                    "publication_date": temporal.source_publication_date,
                    "parsed_publication_date": temporal.parsed_publication_date,
                    "source_age_days": temporal.source_age_days,
                    "freshness_relevant": temporal.freshness_relevant,
                },
                reasons=temporal.reasons,
                missing_information=temporal.missing_information,
            )
        )

        if evidence.applicable_jurisdiction and claim and claim.location_scope:
            claim_region = _normalize_scope(claim.location_scope)
            source_region = _normalize_scope(evidence.applicable_jurisdiction)
            if claim_region == source_region:
                geo_status = DimensionStatus.PARTIAL
                geo_reason = "Claim and source applicability labels match textually; scope has not been independently checked."
            else:
                geo_status = DimensionStatus.NEEDS_REVIEW
                geo_reason = (
                    f"Claim scope {claim.location_scope!r} and source applicability "
                    f"{evidence.applicable_jurisdiction!r} differ textually; this is a review flag, not a resolved conflict."
                )
            geo_missing: list[str] = []
        else:
            geo_status = DimensionStatus.UNKNOWN
            geo_reason = (
                "Publisher jurisdiction, if known, is not treated as the document's applicable geographic scope."
            )
            geo_missing = ["Explicit source applicability jurisdiction"]
            if claim and claim.location_scope:
                geo_missing.append("Comparable source jurisdiction metadata")
        dimensions.append(
            DimensionAssessment(
                dimension=AssessmentDimension.GEOGRAPHIC_JURISDICTION_APPLICABILITY,
                status=geo_status,
                supporting_metadata={
                    "claim_location_scope": claim.location_scope if claim else None,
                    "source_applicable_jurisdiction": evidence.applicable_jurisdiction,
                    "registry_publisher_jurisdiction": identity.jurisdiction,
                },
                reasons=[geo_reason],
                missing_information=geo_missing,
            )
        )

        searchable_text = " ".join(
            part
            for part in (
                evidence.source_title,
                evidence.search_snippet,
                evidence.raw_content,
            )
            if part
        ).casefold()
        lexical_matches: list[str] = []
        if claim is not None:
            for entity in claim.entities:
                if entity and entity.casefold() in searchable_text:
                    lexical_matches.append(f"entity:{entity}")
            for mention in claim.numeric_mentions:
                value = str(mention.get("value", "")).strip()
                if value and value.casefold() in searchable_text:
                    lexical_matches.append(f"number:{value}")
        if lexical_matches:
            specificity_status = DimensionStatus.PARTIAL
            specificity_reasons = [
                "Exact lexical overlap was found in provider-supplied title or content; it is not semantic support or a verified passage."
            ]
            specificity_missing = ["Original-page passage and claim-specific context"]
        else:
            specificity_status = DimensionStatus.UNKNOWN
            specificity_reasons = [
                "No exact claim entity or numeric token was found in available title/content metadata."
            ]
            specificity_missing = ["Claim-specific source passage"]
        dimensions.append(
            DimensionAssessment(
                dimension=AssessmentDimension.EVIDENCE_SPECIFICITY,
                status=specificity_status,
                supporting_metadata={"lexical_overlap_signals": lexical_matches},
                reasons=specificity_reasons,
                missing_information=specificity_missing,
            )
        )

        provenance_fields = {
            "source_title": evidence.source_title,
            "source_hostname": identity.parsed_hostname,
            "retrieved_at_utc": (
                evidence.retrieved_at_utc.isoformat()
                if evidence.retrieved_at_utc
                else None
            ),
            "query_hit_count": len(evidence.query_hits),
            "publisher_name": evidence.publisher_name,
            "source_author": evidence.source_author,
            "attribution": evidence.attribution,
        }
        attribution_missing = [
            name
            for name in ("source_author", "publisher_name", "attribution")
            if not getattr(evidence, name)
        ]
        dimensions.append(
            DimensionAssessment(
                dimension=AssessmentDimension.ATTRIBUTION_PROVENANCE,
                status=(
                    DimensionStatus.PARTIAL
                    if evidence.source_title or evidence.query_hits
                    else DimensionStatus.UNKNOWN
                ),
                supporting_metadata=provenance_fields,
                reasons=[
                    "URL, title, retrieval timestamp, and query-hit metadata preserve search provenance; they do not prove page authorship."
                ],
                missing_information=attribution_missing
                + ["Original-page provenance"],
            )
        )

        commercial_categories = {
            SourceCategory.ESTABLISHED_NEWS_PUBLICATION,
            SourceCategory.INDUSTRY_COMMERCIAL,
            SourceCategory.PERSONAL_BLOG,
            SourceCategory.FORUM_SOCIAL_MEDIA,
        }
        if identity.source_category in commercial_categories:
            editorial_status = DimensionStatus.PARTIAL
            editorial_reasons = [
                "Registry category is a source-type signal only; specific commercial incentives, funding, and editorial limitations were not inspected."
            ]
        else:
            editorial_status = DimensionStatus.UNKNOWN
            editorial_reasons = [
                "No source-specific funding, ownership, or editorial-policy metadata was available."
            ]
        dimensions.append(
            DimensionAssessment(
                dimension=AssessmentDimension.COMMERCIAL_EDITORIAL_LIMITATIONS,
                status=editorial_status,
                supporting_metadata={
                    "registry_source_category": identity.source_category.value,
                    "publisher_name": evidence.publisher_name,
                },
                reasons=editorial_reasons,
                missing_information=[
                    "Source-specific funding and ownership disclosures",
                    "Editorial or commercial policy",
                ],
            )
        )

        if (
            evidence.original_source_verified
            and evidence.verification_authorized
            and evidence.verification_method
            and evidence.verification_provenance
            and evidence.raw_content
            and evidence.source_content_origin != "local_document"
        ):
            completeness = EvidenceCompletenessStatus.ORIGINAL_SOURCE_VERIFIED
            completeness_reason = (
                "Upstream metadata reports original-source verification with a method and provenance; this engine has not revalidated that process."
            )
        elif evidence.raw_content and evidence.source_content_origin == "local_document":
            completeness = EvidenceCompletenessStatus.LOCAL_DOCUMENT_CONTENT
            completeness_reason = (
                "A local source document was attached for review; its relationship to the cited URL is unverified."
            )
        elif evidence.raw_content:
            completeness = EvidenceCompletenessStatus.PROVIDER_RAW_CONTENT
            completeness_reason = (
                "Provider-supplied raw content is present but is not independently verified as original-page content."
            )
        elif evidence.search_snippet:
            completeness = EvidenceCompletenessStatus.SEARCH_SNIPPET
            completeness_reason = (
                "Only a search-result snippet is available; it is not an original-page quotation."
            )
        else:
            completeness = EvidenceCompletenessStatus.UNAVAILABLE
            completeness_reason = "No provider content is available for assessment."
        dimensions.append(
            DimensionAssessment(
                dimension=AssessmentDimension.EVIDENCE_COMPLETENESS,
                status=(
                    DimensionStatus.UNKNOWN
                    if completeness is EvidenceCompletenessStatus.UNAVAILABLE
                    else DimensionStatus.PARTIAL
                ),
                supporting_metadata={
                    "content_status": completeness.value,
                    "source_content_type": evidence.source_content_type,
                    "source_content_origin": evidence.source_content_origin,
                    "local_document_id": evidence.local_document_id,
                    "original_source_verified": evidence.original_source_verified,
                    "verification_authorized": evidence.verification_authorized,
                    "verification_method": evidence.verification_method,
                },
                reasons=[completeness_reason],
                missing_information=(
                    []
                    if completeness is EvidenceCompletenessStatus.ORIGINAL_SOURCE_VERIFIED
                    else ["Authorized original-page content and verification provenance"]
                ),
            )
        )

        independence_status = {
            IndependenceStatus.CONFIRMED_DUPLICATE: DimensionStatus.PARTIAL,
            IndependenceStatus.SAME_PUBLISHER: DimensionStatus.PARTIAL,
            IndependenceStatus.POSSIBLE_SHARED_ORIGIN: DimensionStatus.NEEDS_REVIEW,
            IndependenceStatus.INDEPENDENT_ORIGIN_SUPPORTED: DimensionStatus.PARTIAL,
            IndependenceStatus.INDEPENDENCE_UNKNOWN: DimensionStatus.UNKNOWN,
        }[independence.status]
        dimensions.append(
            DimensionAssessment(
                dimension=AssessmentDimension.SOURCE_INDEPENDENCE,
                status=independence_status,
                supporting_metadata={
                    "group_id": independence.group_id,
                    "relationship": independence.status.value,
                },
                reasons=[
                    "Independence is based only on explicit URL, hostname, duplicate-content, or provider-label signals."
                ],
                missing_information=(
                    ["Independently reviewed origin or publisher relationship"]
                    if independence.status
                    in {
                        IndependenceStatus.INDEPENDENCE_UNKNOWN,
                        IndependenceStatus.POSSIBLE_SHARED_ORIGIN,
                    }
                    else []
                ),
            )
        )
        return dimensions

    @staticmethod
    def _credibility_tier(
        evidence: EvidenceRecordInput,
        identity: RegistryMatchAssessment,
        dimensions: list[DimensionAssessment],
    ) -> tuple[CredibilityTier, list[str]]:
        dimension_map = {item.dimension: item for item in dimensions}
        relation = (evidence.source_relationship or "").strip().casefold()
        relationship_known = relation in {
            "primary",
            "primary_source",
            "secondary",
            "secondary_source",
        }
        attribution_available = bool(
            evidence.publisher_name and (evidence.source_author or evidence.attribution)
        )
        verified_original = (
            evidence.original_source_verified
            and evidence.verification_authorized
            and bool(evidence.verification_method)
            and bool(evidence.verification_provenance)
            and bool(evidence.raw_content)
            and evidence.source_content_origin != "local_document"
        )
        subject_signal = dimension_map[
            AssessmentDimension.SUBJECT_MATTER_RELEVANCE
        ].status in {DimensionStatus.PARTIAL, DimensionStatus.ASSESSED}
        identity_reviewed = (
            identity.status is RegistryMatchStatus.MATCHED_REVIEWED
        )

        if identity.source_category is SourceCategory.UNKNOWN or not identity.matched_domain:
            return (
                CredibilityTier.INSUFFICIENT_INFORMATION,
                [
                    "Publisher identity is not established by the configured registry.",
                    "Insufficient information is not a negative factual or trustworthiness judgment.",
                ],
            )
        if not identity_reviewed:
            return (
                CredibilityTier.LIMITED_SOURCE_CANDIDATE,
                [
                    "A registry domain matched, but its entry is pending review.",
                    "Registry membership alone cannot establish source authority or factual correctness.",
                ],
            )
        if (
            verified_original
            and relationship_known
            and attribution_available
            and subject_signal
        ):
            return (
                CredibilityTier.STRONG_SOURCE_CANDIDATE,
                [
                    "Reviewed registry identity, reported original-content verification, explicit source relationship, attribution, and a subject-scope signal are available.",
                    "This candidate tier is not a factual verdict and still requires human review.",
                ],
            )
        if (
            evidence.raw_content
            and evidence.source_content_origin != "local_document"
            and relationship_known
            and attribution_available
            and subject_signal
        ):
            return (
                CredibilityTier.MODERATE_SOURCE_CANDIDATE,
                [
                    "A reviewed registry identity, provider raw content, explicit source relationship, attribution, and a subject-scope signal are available.",
                    "Provider raw content and domain identity are not independently authenticated.",
                ],
            )
        return (
            CredibilityTier.LIMITED_SOURCE_CANDIDATE,
            [
                "Some source metadata is available, but one or more identity, content, relationship, attribution, or scope dimensions remain incomplete.",
                "Search relevance scores do not contribute to tier selection.",
            ],
        )

    @staticmethod
    def _missing_metadata(
        evidence: EvidenceRecordInput,
        claim: UpstreamClaimSnapshot | None,
        identity: RegistryMatchAssessment,
        temporal: TemporalApplicabilityAssessment,
    ) -> list[str]:
        missing = list(temporal.missing_information)
        if not evidence.source_title:
            missing.append("Source title")
        if not evidence.publisher_name:
            missing.append("Publisher name or byline")
        if not evidence.source_author:
            missing.append("Author")
        if not evidence.source_relationship:
            missing.append("Primary or secondary source relationship")
        if not evidence.raw_content and not evidence.search_snippet:
            missing.append("Source content")
        if (
            identity.status
            is RegistryMatchStatus.MATCHED_PENDING_REVIEW
        ):
            missing.append("Independent review of registry entry")
        if claim and claim.location_scope and not evidence.applicable_jurisdiction:
            missing.append("Source applicability jurisdiction")
        return list(dict.fromkeys(missing))

    @staticmethod
    def _build_summary(
        assessments: list[SourceCredibilityAssessment],
        independence_groups: list[SourceIndependenceGroup],
    ) -> SourceAssessmentSummary:
        return SourceAssessmentSummary(
            assessed_source_count=len(assessments),
            source_category_distribution=dict(
                Counter(assessment.source_category.value for assessment in assessments)
            ),
            credibility_tier_distribution=dict(
                Counter(assessment.credibility_tier.value for assessment in assessments)
            ),
            independence_status_distribution=dict(
                Counter(
                    next(
                        group.status.value
                        for group in independence_groups
                        if group.group_id == assessment.independence_group_id
                    )
                    for assessment in assessments
                )
            ),
            registry_match_count=sum(
                assessment.registry_match.matched_domain is not None
                for assessment in assessments
            ),
            registry_unmatched_count=sum(
                assessment.registry_match.matched_domain is None
                for assessment in assessments
            ),
            registry_matched_domains=sorted(
                {
                    assessment.registry_match.parsed_hostname
                    for assessment in assessments
                    if assessment.registry_match.matched_domain is not None
                    and assessment.registry_match.parsed_hostname is not None
                }
            ),
            registry_unmatched_domains=sorted(
                {
                    assessment.registry_match.parsed_hostname
                    for assessment in assessments
                    if assessment.registry_match.matched_domain is None
                    and assessment.registry_match.parsed_hostname is not None
                }
            ),
            missing_publication_date_count=sum(
                assessment.upstream_evidence.publication_date is None
                for assessment in assessments
            ),
            incomplete_evidence_count=sum(
                assessment.upstream_evidence.source_content_type
                in {"search_snippet", "unavailable"}
                or not assessment.upstream_evidence.raw_content
                for assessment in assessments
            ),
            source_independence_group_count=len(independence_groups),
            upstream_exploratory_source_count=sum(
                assessment.retrieval_mode == "exploratory"
                for assessment in assessments
            ),
        )


def resolve_source_identity(
    evidence: EvidenceRecordInput,
    registry: SourceRegistry,
) -> RegistryMatchAssessment:
    """Resolve a URL hostname safely; never infer identity from text or suffix."""
    parsed = _parse_source_url(evidence.original_url)
    base = {
        "status": parsed["status"],
        "parsed_hostname": parsed["hostname"],
        "canonical_source_url": parsed["canonical_url"],
        "registry_provenance": registry.registry_provenance,
        "identity_signals": parsed["identity_signals"],
        "unverified_identity_signals": parsed["unverified_identity_signals"],
        "warnings": parsed["warnings"],
    }
    if parsed["status"] is not RegistryMatchStatus.UNMATCHED:
        return RegistryMatchAssessment(**base)

    hostname = parsed["hostname"]
    if hostname is None:
        return RegistryMatchAssessment(**base)
    declared_hostname = evidence.source_hostname.lower().rstrip(".")
    if declared_hostname != hostname:
        base["status"] = RegistryMatchStatus.HOST_METADATA_MISMATCH
        base["warnings"] = list(parsed["warnings"]) + [
            "Provider hostname metadata differs from the original URL hostname; the URL metadata was not used to establish a registry match."
        ]
        base["unverified_identity_signals"] = list(
            parsed["unverified_identity_signals"]
        ) + ["source_hostname_metadata_mismatch"]
        return RegistryMatchAssessment(**base)

    matches: list[tuple[int, RegistryEntry, str]] = []
    for entry in registry.entries:
        for raw_domain in entry.canonical_domains:
            domain = raw_domain.lower().rstrip(".")
            if hostname == domain or (
                entry.allow_subdomains and hostname.endswith("." + domain)
            ):
                matches.append((len(domain), entry, domain))
    if not matches:
        if any("gov" in label for label in hostname.split(".")):
            base["unverified_identity_signals"] = list(
                parsed["unverified_identity_signals"]
            ) + ["government_like_hostname_not_registry_evidence"]
        return RegistryMatchAssessment(**base)

    _, entry, domain = max(matches, key=lambda match: match[0])
    base.update(
        {
            "status": (
                RegistryMatchStatus.MATCHED_REVIEWED
                if entry.review_status is RegistryReviewStatus.REVIEWED
                else RegistryMatchStatus.MATCHED_PENDING_REVIEW
            ),
            "matched_domain": domain,
            "organization_name": entry.organization_name,
            "source_category": entry.category,
            "subject_matter_scope": entry.subject_matter_scope,
            "jurisdiction": entry.jurisdiction,
            "registry_review_status": entry.review_status,
            "registry_entry_provenance": entry.provenance,
            "registry_review_notes": entry.review_notes,
            "identity_signals": list(parsed["identity_signals"])
            + [
                "exact_registered_domain_match"
                if hostname == domain
                else "authorized_subdomain_match"
            ],
        }
    )
    return RegistryMatchAssessment(**base)


def assess_temporal_applicability(
    evidence: EvidenceRecordInput,
    claim: UpstreamClaimSnapshot | dict[str, Any] | None,
    *,
    today: date | None = None,
) -> TemporalApplicabilityAssessment:
    """Compare only explicit dates and applicability labels; never resolve facts."""
    if isinstance(claim, dict):
        claim = UpstreamClaimSnapshot.model_validate(claim)
    claim_scope = (
        " ".join(
            part
            for part in (claim.temporal_scope, claim.claim_text)
            if part
        )
        if claim is not None
        else ""
    )
    freshness_relevant = bool(_CURRENT_SCOPE.search(claim_scope))
    claim_date_range = _claim_date_bounds(
        claim.date_mentions if claim is not None else []
    )
    claim_policy_version = _claim_policy_version(claim)
    parsed_publication = _parse_date(evidence.publication_date)
    parsed_effective = _parse_date(evidence.effective_date)
    parsed_expiration = _parse_date(evidence.expiration_date)
    current_date = today or datetime.now(timezone.utc).date()
    age_days = (
        (current_date - parsed_publication).days
        if parsed_publication is not None
        else None
    )
    reasons: list[str] = []
    missing: list[str] = []

    if evidence.publication_date is None:
        missing.append("Source publication date")
        reasons.append(
            "Publication date was not supplied; source freshness remains unknown."
        )
    elif parsed_publication is None:
        missing.append("Parseable source publication date")
        reasons.append(
            "A publication-date value exists but was not parsed as an ISO date."
        )
    else:
        reasons.append(
            "Publication date is upstream metadata and was not independently verified."
        )

    if claim is not None and claim.category in {
        "government_scheme",
        "eligibility_conditional",
    }:
        if not evidence.effective_date:
            missing.append("Policy or scheme effective date")
        if not evidence.expiration_date:
            missing.append("Policy or scheme expiration date")
        if not evidence.policy_version:
            missing.append("Policy or scheme version")
    if claim is not None and claim.location_scope and not evidence.applicable_jurisdiction:
        missing.append("Source applicability jurisdiction")

    geographic_mismatch = False
    if claim and claim.location_scope and evidence.applicable_jurisdiction:
        if _normalize_scope(claim.location_scope) != _normalize_scope(
            evidence.applicable_jurisdiction
        ):
            geographic_mismatch = True
            reasons.append(
                f"Source applicability {evidence.applicable_jurisdiction!r} differs textually from claim scope {claim.location_scope!r}; review is required, not a conflict verdict."
            )
        else:
            reasons.append(
                "Claim and source applicability labels match textually; applicability is not independently verified."
            )

    potentially_stale = False
    temporal_scope_mismatch = False
    if parsed_expiration is not None and parsed_expiration < current_date:
        potentially_stale = True
        reasons.append(
            "The supplied expiration date is in the past; the applicable version requires review."
        )
    elif (
        freshness_relevant
        and age_days is not None
        and age_days > _CURRENT_FACT_REVIEW_DAYS
    ):
        potentially_stale = True
        reasons.append(
            f"The claim explicitly requests current information and the supplied publication date is older than {_CURRENT_FACT_REVIEW_DAYS} days; this is a review flag, not a verdict."
        )
    if claim_date_range and (
        parsed_effective is not None or parsed_expiration is not None
    ):
        claim_start, claim_end = claim_date_range
        if (
            parsed_effective is not None
            and claim_end is not None
            and claim_end < parsed_effective
        ) or (
            parsed_expiration is not None
            and claim_start is not None
            and claim_start > parsed_expiration
        ):
            temporal_scope_mismatch = True
            reasons.append(
                "The explicit claim date falls outside the supplied source effective/expiration window; applicability needs review."
            )
    if claim_policy_version:
        if evidence.policy_version is None:
            missing.append("Source policy or scheme version")
            reasons.append(
                "The claim names a policy or scheme version, but source version metadata is unavailable."
            )
        elif _normalize_version(claim_policy_version) != _normalize_version(
            evidence.policy_version
        ):
            temporal_scope_mismatch = True
            reasons.append(
                f"Claim version {claim_policy_version!r} differs from source version {evidence.policy_version!r}; the applicable version is unresolved."
            )

    if potentially_stale:
        status = TemporalApplicabilityStatus.POSSIBLE_STALE
    elif geographic_mismatch or temporal_scope_mismatch:
        status = TemporalApplicabilityStatus.POSSIBLE_SCOPE_MISMATCH
    elif parsed_publication or parsed_effective or parsed_expiration or evidence.applicable_jurisdiction:
        status = TemporalApplicabilityStatus.PARTIAL
    else:
        status = TemporalApplicabilityStatus.UNKNOWN

    return TemporalApplicabilityAssessment(
        status=status,
        claim_date_mentions=claim.date_mentions if claim else [],
        claim_date_range_start=(
            claim_date_range[0].isoformat()
            if claim_date_range and claim_date_range[0]
            else None
        ),
        claim_date_range_end=(
            claim_date_range[1].isoformat()
            if claim_date_range and claim_date_range[1]
            else None
        ),
        claim_temporal_scope=claim.temporal_scope if claim else None,
        claim_policy_version=claim_policy_version,
        claim_location_scope=claim.location_scope if claim else None,
        source_publication_date=evidence.publication_date,
        parsed_publication_date=(
            parsed_publication.isoformat() if parsed_publication else None
        ),
        source_age_days=age_days,
        source_effective_date=evidence.effective_date,
        source_expiration_date=evidence.expiration_date,
        source_applicable_jurisdiction=evidence.applicable_jurisdiction,
        source_policy_version=evidence.policy_version,
        freshness_relevant=freshness_relevant,
        reasons=reasons,
        missing_information=list(dict.fromkeys(missing)),
    )


def _parse_source_url(url: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": RegistryMatchStatus.INVALID_URL,
        "hostname": None,
        "canonical_url": None,
        "identity_signals": [],
        "unverified_identity_signals": [],
        "warnings": [],
    }
    if not url or url != url.strip() or any(ord(char) <= 32 for char in url):
        result["warnings"] = ["URL is empty or contains whitespace/control characters."]
        return result
    try:
        parsed = urlsplit(url)
    except ValueError:
        result["warnings"] = ["URL could not be parsed."]
        return result
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"} or not parsed.netloc:
        result["status"] = RegistryMatchStatus.UNSAFE_URL
        result["warnings"] = ["Only absolute HTTP and HTTPS URLs are accepted."]
        return result
    if "@" in parsed.netloc or parsed.username is not None or parsed.password is not None:
        result["status"] = RegistryMatchStatus.UNSAFE_URL
        result["warnings"] = ["URLs containing user information are rejected."]
        return result
    try:
        port = parsed.port
    except ValueError:
        result["warnings"] = ["URL port is malformed or out of range."]
        return result
    hostname = parsed.hostname
    if not hostname:
        result["warnings"] = ["URL does not contain a hostname."]
        return result
    hostname = hostname.rstrip(".").lower()
    result["hostname"] = hostname
    if not hostname.isascii() or any(
        label.startswith("xn--") for label in hostname.split(".")
    ):
        result["status"] = RegistryMatchStatus.UNICODE_HOST_UNVERIFIED
        result["unverified_identity_signals"] = [
            "Unicode or punycode hostname is not matched to the ASCII registry."
        ]
        result["warnings"] = [
            "Unicode and punycode hostnames require explicit human review."
        ]
        return result
    if ":" in hostname:
        try:
            ipaddress.ip_address(hostname)
        except ValueError:
            result["warnings"] = ["IP address hostname is malformed."]
            return result
        canonical_host = f"[{hostname}]"
    else:
        labels = hostname.split(".")
        if not all(_DOMAIN_LABEL.fullmatch(label) for label in labels):
            result["warnings"] = ["Hostname contains invalid DNS labels."]
            return result
        canonical_host = hostname

    normalized_netloc = canonical_host
    if port is not None and not (
        (scheme == "http" and port == 80)
        or (scheme == "https" and port == 443)
    ):
        normalized_netloc += f":{port}"
    query_items = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if key.casefold() not in _TRACKING_QUERY_KEYS
        and not key.casefold().startswith("utm_")
    ]
    normalized_query = urlencode(sorted(query_items), doseq=True)
    canonical_url = urlunsplit(
        (scheme, normalized_netloc, parsed.path or "/", normalized_query, "")
    )
    transport_signal = "https_transport" if scheme == "https" else "http_transport"
    result["status"] = RegistryMatchStatus.UNMATCHED
    result["canonical_url"] = canonical_url
    result["identity_signals"] = [transport_signal]
    result["unverified_identity_signals"] = [
        f"{transport_signal}_not_authenticity_proof"
    ]
    return result


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    candidate = value.strip()
    try:
        return date.fromisoformat(candidate[:10])
    except ValueError:
        try:
            return datetime.fromisoformat(
                candidate.replace("Z", "+00:00")
            ).date()
        except ValueError:
            return None


def _claim_date_bounds(
    date_mentions: list[str],
) -> tuple[date | None, date | None] | None:
    dates: list[tuple[date, date]] = []
    for mention in date_mentions:
        parsed = _parse_date(mention)
        if parsed is not None:
            dates.append((parsed, parsed))
            continue
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", mention)
        if year_match:
            year = int(year_match.group(1))
            dates.append((date(year, 1, 1), date(year, 12, 31)))
    if not dates:
        return None
    return min(item[0] for item in dates), max(item[1] for item in dates)


def _claim_policy_version(claim: UpstreamClaimSnapshot | None) -> str | None:
    if claim is None:
        return None
    text = " ".join(
        [
            claim.claim_text or "",
            claim.temporal_scope or "",
            *claim.applicability_qualifiers,
        ]
    )
    match = re.search(
        r"\b(?:policy|scheme)\s+(?:version|v)\s*([A-Za-z0-9][A-Za-z0-9._-]*)"
        r"|\bversion\s*(?:v)?([A-Za-z0-9][A-Za-z0-9._-]*)",
        text,
        re.IGNORECASE,
    )
    return next((group for group in match.groups() if group), None) if match else None


def _normalize_version(value: str) -> str:
    normalized = _normalize_scope(value)
    return normalized[1:] if normalized.startswith("v") else normalized


def _normalize_scope(value: str) -> str:
    return " ".join(value.casefold().split()).strip(" .,:;")
