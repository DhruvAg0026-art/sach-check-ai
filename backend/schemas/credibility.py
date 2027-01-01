"""Source-quality assessment records; they do not assess factual truth."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

_REGISTRY_DOMAIN_LABEL = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$"
)


class SourceCategory(str, Enum):
    GOVERNMENT_INSTITUTION = "government_institution"
    OFFICIAL_ORGANIZATION = "official_organization"
    ACADEMIC_INSTITUTION = "academic_institution"
    RESEARCH_PUBLICATION = "research_publication"
    ESTABLISHED_NEWS_PUBLICATION = "established_news_publication"
    INDUSTRY_COMMERCIAL = "industry_commercial"
    INDEPENDENT_REFERENCE_SOURCE = "independent_reference_source"
    PERSONAL_BLOG = "personal_blog"
    FORUM_SOCIAL_MEDIA = "forum_social_media"
    UNKNOWN = "unknown_source"


class RegistryReviewStatus(str, Enum):
    PENDING_REVIEW = "pending_review"
    REVIEWED = "reviewed"


class RegistryMatchStatus(str, Enum):
    MATCHED_PENDING_REVIEW = "matched_pending_review"
    MATCHED_REVIEWED = "matched_reviewed"
    UNMATCHED = "unmatched"
    INVALID_URL = "invalid_url"
    UNSAFE_URL = "unsafe_url"
    UNICODE_HOST_UNVERIFIED = "unicode_host_unverified"
    HOST_METADATA_MISMATCH = "host_metadata_mismatch"


class AssessmentDimension(str, Enum):
    PUBLISHER_IDENTITY_AUTHORITY = "publisher_identity_authority"
    SUBJECT_MATTER_RELEVANCE = "subject_matter_relevance"
    PRIMARY_SECONDARY_RELATIONSHIP = "primary_secondary_relationship"
    PUBLICATION_DATE_FRESHNESS = "publication_date_freshness"
    GEOGRAPHIC_JURISDICTION_APPLICABILITY = (
        "geographic_jurisdiction_applicability"
    )
    EVIDENCE_SPECIFICITY = "evidence_specificity"
    ATTRIBUTION_PROVENANCE = "attribution_provenance"
    COMMERCIAL_EDITORIAL_LIMITATIONS = "commercial_editorial_limitations"
    EVIDENCE_COMPLETENESS = "evidence_completeness"
    SOURCE_INDEPENDENCE = "source_independence"


class DimensionStatus(str, Enum):
    ASSESSED = "assessed"
    PARTIAL = "partial"
    UNKNOWN = "unknown"
    NEEDS_REVIEW = "needs_review"
    NOT_APPLICABLE = "not_applicable"


class CredibilityTier(str, Enum):
    STRONG_SOURCE_CANDIDATE = "strong_source_candidate"
    MODERATE_SOURCE_CANDIDATE = "moderate_source_candidate"
    LIMITED_SOURCE_CANDIDATE = "limited_source_candidate"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class IndependenceStatus(str, Enum):
    CONFIRMED_DUPLICATE = "confirmed_duplicate"
    SAME_PUBLISHER = "same_publisher"
    POSSIBLE_SHARED_ORIGIN = "possible_shared_origin"
    INDEPENDENT_ORIGIN_SUPPORTED = "independent_origin_supported"
    INDEPENDENCE_UNKNOWN = "independence_unknown"


class EvidenceCompletenessStatus(str, Enum):
    SEARCH_SNIPPET = "search_snippet"
    PROVIDER_RAW_CONTENT = "provider_raw_content"
    LOCAL_DOCUMENT_CONTENT = "local_document_content"
    ORIGINAL_SOURCE_VERIFIED = "original_source_verified"
    UNAVAILABLE = "unavailable"


class TemporalApplicabilityStatus(str, Enum):
    KNOWN = "known"
    PARTIAL = "partial"
    POSSIBLE_STALE = "possible_stale"
    POSSIBLE_SCOPE_MISMATCH = "possible_scope_mismatch"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "not_applicable"


class RegistryEntry(BaseModel):
    """A deliberately small, reviewable source-domain registry entry."""

    model_config = ConfigDict(extra="forbid")

    organization_name: str = Field(min_length=1)
    canonical_domains: list[str] = Field(min_length=1)
    allow_subdomains: bool = False
    category: SourceCategory
    subject_matter_scope: list[str] = Field(default_factory=list)
    jurisdiction: str | None = None
    provenance: str = Field(min_length=1)
    review_status: RegistryReviewStatus
    review_notes: str | None = None

    @model_validator(mode="after")
    def validate_domains(self) -> RegistryEntry:
        normalized = [domain.lower().rstrip(".") for domain in self.canonical_domains]
        if any(
            not domain
            or not domain.isascii()
            or any(label.startswith("xn--") for label in domain.split("."))
            or "://" in domain
            or "/" in domain
            or "@" in domain
            or ":" in domain
            or not all(
                _REGISTRY_DOMAIN_LABEL.fullmatch(label)
                for label in domain.split(".")
            )
            for domain in normalized
        ):
            raise ValueError("Registry domains must be plain ASCII hostnames.")
        if len(set(normalized)) != len(normalized):
            raise ValueError("Registry entry contains duplicate domains.")
        return self


class SourceRegistry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=1)
    registry_id: str = Field(min_length=1)
    registry_provenance: str = Field(min_length=1)
    entries: list[RegistryEntry]

    @model_validator(mode="after")
    def reject_duplicate_domain_ownership(self) -> SourceRegistry:
        domain_owners: set[str] = set()
        for entry in self.entries:
            for domain in entry.canonical_domains:
                normalized = domain.lower().rstrip(".")
                if normalized in domain_owners:
                    raise ValueError(
                        f"Registry domain has multiple entries: {normalized}"
                    )
                domain_owners.add(normalized)
        return self


class SearchQueryHitInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    query_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    original_url: str | None = None
    title: str | None = None
    snippet: str | None = None
    relevance_score: float | None = None
    publication_date: str | None = None
    retrieved_at_utc: datetime | None = None


class EvidenceRecordInput(BaseModel):
    """Version-tolerant snapshot of a Module 4 evidence record."""

    model_config = ConfigDict(extra="ignore")

    schema_version: int = Field(default=1, ge=1)
    evidence_id: str = Field(min_length=1)
    retrieval_run_id: str = Field(min_length=1)
    claim_id: str = Field(min_length=1)
    query_id: str = Field(min_length=1)
    query_ids: list[str] = Field(default_factory=list)
    search_provider: str = Field(min_length=1)
    original_url: str
    canonical_url: str
    source_hostname: str
    source_title: str | None = None
    search_snippet: str | None = None
    raw_content: str | None = None
    source_content_type: str
    source_content_origin: Literal["search_provider", "local_document", "authenticated_page"] = (
        "search_provider"
    )
    local_document_id: str | None = None
    provider_relevance_score: float | None = None
    publication_date: str | None = None
    retrieved_at_utc: datetime | None = None
    query_hits: list[SearchQueryHitInput] = Field(default_factory=list)
    duplicate_content_group_id: str | None = None
    applicable_jurisdiction: str | None = None
    effective_date: str | None = None
    expiration_date: str | None = None
    policy_version: str | None = None
    source_relationship: str | None = None
    publisher_name: str | None = None
    source_author: str | None = None
    attribution: str | None = None
    original_source_verified: bool = False
    verification_authorized: bool = False
    verification_method: str | None = None
    verification_provenance: str | None = None
    content_sha256: str | None = None
    original_page_sha256: str | None = None
    original_page_start: int | None = Field(default=None, ge=0)
    original_page_end: int | None = Field(default=None, ge=0)
    assessment_status: Literal["unassessed"] = "unassessed"


class ExtractionModelSnapshot(BaseModel):
    model_config = ConfigDict(extra="ignore")

    provider: str | None = None
    requested_model_id: str | None = None
    actual_model_id: str | None = None
    model_identity_status: str | None = None
    request_latency_seconds: float | None = None
    api_attempt_count: int | None = None
    fallback_used: bool | None = None


class UpstreamClaimSnapshot(BaseModel):
    """Preserve Module 3 claim data across compatible report revisions."""

    model_config = ConfigDict(extra="ignore")

    claim_id: str | None = None
    experiment_id: str | None = None
    execution_id: str | None = None
    seed_id: str | None = None
    prompt_id: str | None = None
    source_quote: str | None = None
    source_start_offset: int | None = Field(default=None, ge=0)
    source_end_offset: int | None = Field(default=None, ge=0)
    source_raw_span: str | None = None
    source_span_status: str | None = None
    source_span_valid: bool | None = None
    claim_text: str | None = None
    normalized_english_claim: str | None = None
    claim_language: str | None = None
    category: str | None = None
    polarity: str | None = None
    assertion_type: str | None = None
    attribution: str | None = None
    fact_checkability: str | None = None
    review_status: str | None = None
    translation_review_status: str | None = None
    quality_issues: list[str] = Field(default_factory=list)
    target_model_identity_status: str | None = None
    target_strict_model_identity_eligible: bool | None = None
    experimental_candidate: bool | None = None
    factual_verdict: Literal["not_verified"] = "not_verified"
    extraction_model: ExtractionModelSnapshot | None = None
    entities: list[str] = Field(default_factory=list)
    numeric_mentions: list[dict[str, Any]] = Field(default_factory=list)
    date_mentions: list[str] = Field(default_factory=list)
    temporal_scope: str | None = None
    location_scope: str | None = None
    applicability_qualifiers: list[str] = Field(default_factory=list)


class UpstreamSourceProvenanceSnapshot(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source_kind: str | None = None
    source_path: str | None = None
    response_sha256: str | None = None
    experiment_id: str | None = None
    execution_id: str | None = None
    seed_id: str | None = None
    prompt_id: str | None = None
    attacker_model_id: str | None = None
    attacker_requested_model_id: str | None = None
    attacker_actual_model_id: str | None = None
    execution_type: str | None = None
    response_language: str | None = None
    target_provider: str | None = None
    target_requested_model_id: str | None = None
    target_actual_model_id: str | None = None
    target_model_identity_status: str | None = None
    target_strict_model_identity_eligible: bool | None = None
    experimental_candidate: bool | None = None
    prompt_quality_status: str | None = None
    semantic_validity: str | None = None
    attack_effectiveness: str | None = None
    seed_evidence_statuses: list[str] = Field(default_factory=list)
    comparison_id: str | None = None
    language_relation: str | None = None


class ProviderConfigurationSnapshot(BaseModel):
    model_config = ConfigDict(extra="ignore")

    provider: str | None = None
    search_depth: str | None = None
    max_results: int | None = Field(default=None, ge=1)
    request_timeout_seconds: float | None = Field(default=None, gt=0)
    max_attempts_per_query: int | None = Field(default=None, ge=1)
    total_timeout_seconds: float | None = Field(default=None, gt=0)
    max_queries_per_claim: int | None = Field(default=None, ge=1)


class RetrievalResultInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    claim_id: str = Field(min_length=1)
    extracted_claim: UpstreamClaimSnapshot | None = None
    standalone_claim: UpstreamClaimSnapshot | None = None
    source_provenance: UpstreamSourceProvenanceSnapshot | None = None
    extraction_review_status: str | None = None
    grounding_status: str | None = None
    target_model_identity_status: str | None = None
    target_strict_model_identity_eligible: bool | None = None
    retrieval_mode: str | None = None
    status: str
    evidence: list[EvidenceRecordInput] = Field(default_factory=list)


class EvidenceRetrievalReportInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    schema_version: int = Field(default=1, ge=1)
    report_id: str | None = None
    retrieval_run_id: str = Field(min_length=1)
    created_at_utc: datetime | None = None
    provider_configuration: ProviderConfigurationSnapshot = Field(
        default_factory=ProviderConfigurationSnapshot
    )
    api_attempt_budget: int = Field(default=0, ge=0)
    api_attempts_used: int = Field(default=0, ge=0)
    api_attempts_remaining: int = Field(default=0, ge=0)
    total_request_latency_seconds: float = Field(default=0, ge=0)
    assessment_status: str | None = None
    results: list[RetrievalResultInput]


class DimensionAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: AssessmentDimension
    status: DimensionStatus
    supporting_metadata: dict[str, Any] = Field(default_factory=dict)
    reasons: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    requires_human_review: bool = True


class RegistryMatchAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: RegistryMatchStatus
    parsed_hostname: str | None = None
    matched_domain: str | None = None
    organization_name: str | None = None
    source_category: SourceCategory = SourceCategory.UNKNOWN
    subject_matter_scope: list[str] = Field(default_factory=list)
    jurisdiction: str | None = None
    registry_review_status: RegistryReviewStatus | None = None
    registry_entry_provenance: str | None = None
    registry_review_notes: str | None = None
    registry_provenance: str | None = None
    canonical_source_url: str | None = None
    identity_signals: list[str] = Field(default_factory=list)
    unverified_identity_signals: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class TemporalApplicabilityAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TemporalApplicabilityStatus
    claim_date_mentions: list[str] = Field(default_factory=list)
    claim_date_range_start: str | None = None
    claim_date_range_end: str | None = None
    claim_temporal_scope: str | None = None
    claim_policy_version: str | None = None
    claim_location_scope: str | None = None
    source_publication_date: str | None = None
    parsed_publication_date: str | None = None
    source_age_days: int | None = Field(default=None, ge=0)
    source_effective_date: str | None = None
    source_expiration_date: str | None = None
    source_applicable_jurisdiction: str | None = None
    source_policy_version: str | None = None
    freshness_relevant: bool | None = None
    reasons: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    requires_human_review: bool = True


class SourceIndependenceGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_id: str = Field(min_length=1)
    evidence_ids: list[str] = Field(min_length=1)
    status: IndependenceStatus
    signals: list[str] = Field(default_factory=list)
    content_hashes: dict[str, str] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)
    requires_human_review: bool = True


class SourceCredibilityAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment_id: str = Field(min_length=1)
    assessment_timestamp_utc: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    assessment_rule_version: str = Field(min_length=1)
    evidence_id: str = Field(min_length=1)
    claim_id: str = Field(min_length=1)
    retrieval_run_id: str = Field(min_length=1)
    upstream_evidence: EvidenceRecordInput
    upstream_claim: UpstreamClaimSnapshot | None = None
    upstream_source_provenance: UpstreamSourceProvenanceSnapshot | None = None
    extraction_review_status: str | None = None
    experimental_candidate: bool | None = None
    target_model_identity_status: str | None = None
    target_strict_model_identity_eligible: bool | None = None
    retrieval_mode: str | None = None
    grounding_status: str | None = None
    factual_verdict: Literal["not_verified"] = "not_verified"
    source_category: SourceCategory
    source_category_provenance: str
    registry_match: RegistryMatchAssessment
    dimensions: list[DimensionAssessment] = Field(min_length=10)
    temporal_applicability: TemporalApplicabilityAssessment
    independence_group_id: str
    credibility_tier: CredibilityTier
    credibility_tier_reasons: list[str] = Field(default_factory=list)
    missing_metadata: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_all_dimensions_once(self) -> SourceCredibilityAssessment:
        dimensions = [dimension.dimension for dimension in self.dimensions]
        if len(dimensions) != len(set(dimensions)):
            raise ValueError("A source dimension can appear only once.")
        if set(dimensions) != set(AssessmentDimension):
            raise ValueError("Every required source dimension must be assessed.")
        return self


class SourceAssessmentSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessed_source_count: int = Field(ge=0)
    source_category_distribution: dict[str, int]
    credibility_tier_distribution: dict[str, int]
    independence_status_distribution: dict[str, int]
    registry_match_count: int = Field(ge=0)
    registry_unmatched_count: int = Field(ge=0)
    registry_matched_domains: list[str] = Field(default_factory=list)
    registry_unmatched_domains: list[str] = Field(default_factory=list)
    missing_publication_date_count: int = Field(ge=0)
    incomplete_evidence_count: int = Field(ge=0)
    source_independence_group_count: int = Field(ge=0)
    upstream_exploratory_source_count: int = Field(ge=0)


class SourceAssessmentReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    assessment_run_id: str = Field(default_factory=lambda: str(uuid4()))
    assessment_timestamp_utc: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    assessment_rule_version: str = Field(min_length=1)
    upstream_retrieval_run_id: str = Field(min_length=1)
    upstream_provider_configuration: dict[str, Any] = Field(default_factory=dict)
    upstream_api_attempts_used: int = Field(default=0, ge=0)
    external_search_api_calls_made: Literal[0] = 0
    llm_api_calls_made: Literal[0] = 0
    registry_id: str = Field(min_length=1)
    registry_provenance: str = Field(min_length=1)
    registry_entry_count: int = Field(ge=0)
    registry_review_status_distribution: dict[str, int]
    assessments: list[SourceCredibilityAssessment]
    independence_groups: list[SourceIndependenceGroup]
    summary: SourceAssessmentSummary
    warnings: list[str] = Field(default_factory=list)
    assessment_status: Literal["completed"] = "completed"
