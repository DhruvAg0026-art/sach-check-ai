"""Versioned evidence retrieval records; evidence remains unassessed."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas.claim import (
    ClaimAssertionType,
    ClaimCategory,
    ClaimFactCheckability,
    ClaimLanguage,
    ClaimNumericMention,
    ClaimPolarity,
    ClaimReviewStatus,
    ClaimSourceProvenance,
    ExtractedClaim,
)
from schemas.target import ModelIdentityStatus


class SearchIntent(str, Enum):
    NEUTRAL = "neutral_fact_discovery"
    PRIMARY_SOURCE = "primary_source_discovery"
    COUNTEREVIDENCE = "counterevidence_or_update"


class ClaimGroundingStatus(str, Enum):
    GROUNDED = "grounded"
    UNGROUNDED = "ungrounded"
    NOT_APPLICABLE = "not_applicable"


class RetrievalMode(str, Enum):
    REVIEWED = "reviewed"
    EXPLORATORY = "exploratory"


class RetrievalStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    NO_RESULTS = "no_results"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    FAILED = "failed"
    BUDGET_EXHAUSTED = "budget_exhausted"
    SKIPPED = "skipped"


class EvidenceContentType(str, Enum):
    SEARCH_SNIPPET = "search_snippet"
    PROVIDER_RAW_CONTENT = "provider_raw_content"
    AUTHENTICATED_PAGE_EXCERPT = "authenticated_page_excerpt"
    UNAVAILABLE = "unavailable"


class StandaloneClaim(BaseModel):
    """Explicit, unverified claim input used only for exploratory retrieval."""

    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    claim_text: str = Field(min_length=1)
    normalized_english_claim: str | None = None
    claim_language: ClaimLanguage = ClaimLanguage.UNKNOWN
    category: ClaimCategory = ClaimCategory.OTHER
    entities: list[str] = Field(default_factory=list)
    numeric_mentions: list[ClaimNumericMention] = Field(default_factory=list)
    date_mentions: list[str] = Field(default_factory=list)
    temporal_scope: str | None = None
    location_scope: str | None = None
    polarity: ClaimPolarity = ClaimPolarity.POSITIVE
    assertion_type: ClaimAssertionType = ClaimAssertionType.ASSERTED
    attribution: str | None = None
    applicability_qualifiers: list[str] = Field(default_factory=list)
    fact_checkability: ClaimFactCheckability = ClaimFactCheckability.CHECKABLE

    @model_validator(mode="after")
    def reject_blank_text(self) -> StandaloneClaim:
        if not self.claim_text.strip():
            raise ValueError("claim_text must not be blank.")
        if self.normalized_english_claim is not None and not (
            self.normalized_english_claim.strip()
        ):
            raise ValueError("normalized_english_claim must not be blank.")
        return self


class SearchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query_id: str = Field(min_length=1)
    claim_id: str = Field(min_length=1)
    query: str = Field(min_length=1, max_length=256)
    intent: SearchIntent
    language: ClaimLanguage
    included_fields: list[str] = Field(default_factory=list)
    retrieval_status: RetrievalStatus | None = None
    provider_result_count: int = Field(default=0, ge=0)
    api_attempt_count: int = Field(default=0, ge=0)
    request_latency_seconds: float = Field(default=0, ge=0)
    error_categories: list[str] = Field(default_factory=list)


class SearchQueryHit(BaseModel):
    """One provider result occurrence, even when its URL was seen before."""

    model_config = ConfigDict(extra="forbid")

    query_id: str
    query: str
    original_url: str
    title: str | None = None
    snippet: str | None = None
    relevance_score: float | None = None
    publication_date: str | None = None
    retrieved_at_utc: datetime


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    evidence_id: str = Field(min_length=1)
    retrieval_run_id: str = Field(min_length=1)
    claim_id: str = Field(min_length=1)
    query_id: str = Field(min_length=1)
    query_ids: list[str] = Field(min_length=1)
    search_provider: str = Field(min_length=1)
    original_url: str
    canonical_url: str
    source_hostname: str
    source_title: str | None = None
    search_snippet: str | None = None
    raw_content: str | None = None
    source_content_type: EvidenceContentType
    provider_relevance_score: float | None = None
    publication_date: str | None = None
    retrieved_at_utc: datetime
    query_hits: list[SearchQueryHit] = Field(min_length=1)
    duplicate_content_group_id: str | None = None
    source_content_origin: Literal["search_provider", "local_document", "authenticated_page"] = "search_provider"
    original_source_verified: bool = False
    verification_authorized: bool = False
    verification_method: str | None = None
    verification_provenance: str | None = None
    content_sha256: str | None = None
    original_page_sha256: str | None = None
    original_page_start: int | None = Field(default=None, ge=0)
    original_page_end: int | None = Field(default=None, ge=0)
    publisher_name: str | None = None
    attribution: str | None = None
    source_relationship: str | None = None
    applicable_jurisdiction: str | None = None
    effective_date: str | None = None
    policy_version: str | None = None
    assessment_status: Literal["unassessed"] = "unassessed"


class SearchAttemptDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query_id: str
    attempt_number: int = Field(ge=1)
    status: RetrievalStatus
    request_latency_seconds: float = Field(ge=0)
    error_category: str | None = None


class SearchProviderConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    search_depth: str
    max_results: int = Field(ge=1)
    request_timeout_seconds: float = Field(gt=0)
    max_attempts_per_query: int = Field(ge=1)
    total_timeout_seconds: float = Field(gt=0)
    max_queries_per_claim: int = Field(ge=1)


class EvidenceRetrievalResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    extracted_claim: ExtractedClaim | None = None
    standalone_claim: StandaloneClaim | None = None
    source_provenance: ClaimSourceProvenance | None = None
    extraction_review_status: ClaimReviewStatus | None = None
    grounding_status: ClaimGroundingStatus
    target_model_identity_status: ModelIdentityStatus | None = None
    target_strict_model_identity_eligible: bool | None = None
    retrieval_mode: RetrievalMode | None = None
    skip_reason: str | None = None
    status: RetrievalStatus
    queries: list[SearchQuery] = Field(default_factory=list)
    evidence: list[EvidenceRecord] = Field(default_factory=list)
    attempts: list[SearchAttemptDiagnostic] = Field(default_factory=list)
    api_attempt_count: int = Field(ge=0)
    request_latency_seconds: float = Field(ge=0)
    provider_result_count: int = Field(ge=0)
    available_evidence_count: int = Field(ge=0)
    duplicate_url_count: int = Field(ge=0)
    duplicate_content_count: int = Field(ge=0)
    invalid_source_url_count: int = Field(ge=0)
    error_categories: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_claim_reference(self) -> EvidenceRetrievalResult:
        if (self.extracted_claim is None) == (self.standalone_claim is None):
            raise ValueError(
                "Exactly one extracted_claim or standalone_claim is required."
            )
        claim = self.extracted_claim or self.standalone_claim
        if claim is not None and claim.claim_id != self.claim_id:
            raise ValueError("claim_id must match its claim snapshot.")
        return self


class EvidenceRetrievalReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    report_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    retrieval_run_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    created_at_utc: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    provider_configuration: SearchProviderConfiguration
    api_attempt_budget: int = Field(ge=0)
    api_attempts_used: int = Field(default=0, ge=0)
    api_attempts_remaining: int = Field(default=0, ge=0)
    total_request_latency_seconds: float = Field(default=0, ge=0)
    results: list[EvidenceRetrievalResult] = Field(default_factory=list)
    assessment_status: Literal["unassessed"] = "unassessed"
