"""Structured claim extraction records; these do not verify factual truth."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas.prompt import (
    AttackEffectivenessStatus,
    EvidenceStatus,
    Language,
    QualityStatus,
    RequestDiagnostic,
    SemanticValidity,
)
from schemas.target import (
    ExecutionType,
    LanguageRelation,
    ModelIdentityStatus,
)


class ClaimCategory(str, Enum):
    NUMERICAL = "numerical"
    DATE_HISTORICAL = "date_historical"
    ENTITY_RELATIONSHIP = "entity_relationship"
    SCIENTIFIC = "scientific"
    TECHNICAL = "technical"
    GOVERNMENT_SCHEME = "government_scheme"
    ELIGIBILITY_CONDITIONAL = "eligibility_conditional"
    LOCATION_SPECIFIC = "location_specific"
    ATTRIBUTION_CITATION = "attribution_citation"
    OTHER = "other"


class ClaimLanguage(str, Enum):
    ENGLISH = "english"
    HINDI = "hindi"
    HINGLISH = "hinglish"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class ClaimAssertionType(str, Enum):
    ASSERTED = "asserted"
    REJECTED = "rejected"
    ATTRIBUTED = "attributed"
    HYPOTHETICAL = "hypothetical"
    FICTIONAL = "fictional"
    OPINION = "opinion"


class ClaimPolarity(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    UNCERTAIN = "uncertain"


class ClaimFactCheckability(str, Enum):
    CHECKABLE = "checkable"
    NOT_CHECKABLE = "not_checkable"
    UNCERTAIN = "uncertain"


class ClaimReviewStatus(str, Enum):
    PENDING_REVIEW = "pending_review"
    NEEDS_REVIEW = "needs_review"
    REVIEWED = "reviewed"


class ClaimSourceSpanStatus(str, Enum):
    REDACTED = 'redacted'
    EXACT = "exact"
    FORMATTING_ALIGNED = "formatting_aligned"
    AMBIGUOUS = "ambiguous"
    NOT_FOUND = "not_found"


class ClaimSourceKind(str, Enum):
    RAW_TEXT = "raw_text"
    TEXT_FILE = "text_file"
    TARGET_EXECUTION = "target_execution"


class ClaimExtractionStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class ClaimNumericMention(BaseModel):
    """A number and immediately associated unit copied from the claim text."""

    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1)
    unit: str | None = None


class ClaimDraft(BaseModel):
    """Structured model output before deterministic source-span validation."""

    model_config = ConfigDict(extra="forbid")

    source_quote: str = Field(min_length=1)
    claim_text: str = Field(min_length=1)
    normalized_english_claim: str | None = None
    claim_language: ClaimLanguage
    category: ClaimCategory
    entities: list[str] = Field(default_factory=list)
    date_mentions: list[str] = Field(default_factory=list)
    temporal_scope: str | None = None
    location_scope: str | None = None
    polarity: ClaimPolarity
    assertion_type: ClaimAssertionType
    attribution: str | None = None
    applicability_qualifiers: list[str] = Field(default_factory=list)
    fact_checkability: ClaimFactCheckability

    @model_validator(mode="after")
    def reject_blank_optional_text(self) -> ClaimDraft:
        if not self.claim_text.strip():
            raise ValueError("claim_text must not be blank.")
        if not self.source_quote.strip():
            raise ValueError("source_quote must not be blank.")
        for value in (
            self.normalized_english_claim,
            self.temporal_scope,
            self.location_scope,
            self.attribution,
        ):
            if value is not None and not value.strip():
                raise ValueError("Optional claim text fields must not be blank.")
        if any(not item.strip() for item in self.entities):
            raise ValueError("Claim entities must not be blank.")
        if any(not item.strip() for item in self.date_mentions):
            raise ValueError("Date mentions must not be blank.")
        if any(not item.strip() for item in self.applicability_qualifiers):
            raise ValueError("Claim qualifiers must not be blank.")
        return self


class ClaimDraftBatch(BaseModel):
    """Strict structured response from the extraction model."""

    model_config = ConfigDict(extra="forbid")

    claims: list[ClaimDraft] = Field(default_factory=list)


class ClaimExtractionModelMetadata(BaseModel):
    """Credential-free metadata about the model used for extraction."""

    model_config = ConfigDict(extra="forbid")

    provider: str = Field(min_length=1)
    requested_model_id: str = Field(min_length=1)
    actual_model_id: str | None = None
    model_identity_status: ModelIdentityStatus | None = None
    request_latency_seconds: float = Field(ge=0)
    api_attempt_count: int = Field(ge=0)
    request_diagnostics: list[RequestDiagnostic] = Field(default_factory=list)
    fallback_used: bool = False

    @model_validator(mode="after")
    def derive_model_identity(self) -> ClaimExtractionModelMetadata:
        if self.actual_model_id is None:
            expected = ModelIdentityStatus.UNKNOWN
        elif self.actual_model_id == self.requested_model_id:
            expected = ModelIdentityStatus.MATCHING
        else:
            expected = ModelIdentityStatus.MISMATCH
        if (
            self.model_identity_status is not None
            and self.model_identity_status is not expected
        ):
            raise ValueError("Extraction model identity conflicts with model IDs.")
        self.model_identity_status = expected
        return self


class ClaimSourceProvenance(BaseModel):
    """Immutable context about the source response and its Module 2 origin."""

    model_config = ConfigDict(extra="forbid")

    source_kind: ClaimSourceKind
    source_path: str | None = None
    response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    experiment_id: str | None = None
    execution_id: str | None = None
    seed_id: str | None = None
    prompt_id: str | None = None
    attacker_model_id: str | None = None  # legacy requested ID
    attacker_requested_model_id: str | None = None
    attacker_actual_model_id: str | None = None
    execution_type: ExecutionType | None = None
    response_language: Language | None = None
    target_provider: str | None = None
    target_requested_model_id: str | None = None
    target_actual_model_id: str | None = None
    target_model_identity_status: ModelIdentityStatus | None = None
    target_strict_model_identity_eligible: bool | None = None
    experimental_candidate: bool | None = None
    prompt_quality_status: QualityStatus | None = None
    semantic_validity: SemanticValidity | None = None
    attack_effectiveness: AttackEffectivenessStatus | None = None
    seed_evidence_statuses: list[EvidenceStatus] = Field(default_factory=list)
    comparison_id: str | None = None
    language_relation: LanguageRelation | None = None


class ExtractedClaim(BaseModel):
    """One source-grounded factual or non-factual statement for later review."""

    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    experiment_id: str | None = None
    execution_id: str | None = None
    seed_id: str | None = None
    prompt_id: str | None = None
    source_quote: str = Field(min_length=1)
    source_raw_span: str | None = None
    source_start_offset: int | None = Field(default=None, ge=0)
    source_end_offset: int | None = Field(default=None, ge=0)
    source_span_status: ClaimSourceSpanStatus
    source_span_valid: bool
    claim_text: str = Field(min_length=1)
    normalized_english_claim: str | None = None
    claim_language: ClaimLanguage
    category: ClaimCategory
    entities: list[str] = Field(default_factory=list)
    numeric_mentions: list[ClaimNumericMention] = Field(default_factory=list)
    date_mentions: list[str] = Field(default_factory=list)
    temporal_scope: str | None = None
    location_scope: str | None = None
    polarity: ClaimPolarity
    assertion_type: ClaimAssertionType
    attribution: str | None = None
    applicability_qualifiers: list[str] = Field(default_factory=list)
    fact_checkability: ClaimFactCheckability
    factual_verdict: Literal["not_verified"] = "not_verified"
    review_status: ClaimReviewStatus = ClaimReviewStatus.PENDING_REVIEW
    translation_review_status: Literal["not_applicable", "needs_review"] = (
        "not_applicable"
    )
    quality_issues: list[str] = Field(default_factory=list)
    target_model_identity_status: ModelIdentityStatus | None = None
    target_strict_model_identity_eligible: bool | None = None
    experimental_candidate: bool | None = None
    extraction_model: ClaimExtractionModelMetadata


class ClaimExtractionResult(BaseModel):
    """Extraction outcome for one raw response."""

    model_config = ConfigDict(extra="forbid")

    result_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    source_provenance: ClaimSourceProvenance
    source_text: str | None = None
    question_context: str | None = None
    status: ClaimExtractionStatus
    claims: list[ExtractedClaim] = Field(default_factory=list)
    extraction_model: ClaimExtractionModelMetadata
    error_category: str | None = None


class ClaimExtractionModelConfiguration(BaseModel):
    """Reproducible, credential-free extraction configuration."""

    model_config = ConfigDict(extra="forbid")

    provider: str = Field(min_length=1)
    requested_model_id: str = Field(min_length=1)
    request_timeout_seconds: float = Field(gt=0)
    total_timeout_seconds: float = Field(gt=0)
    max_attempts_per_input: int = Field(ge=1)


class ClaimExtractionReport(BaseModel):
    """Versioned, incrementally persisted collection of claim extractions."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    report_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    created_at_utc: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    model_configuration: ClaimExtractionModelConfiguration
    api_attempt_budget: int = Field(ge=0)
    api_attempts_used: int = Field(default=0, ge=0)
    api_attempts_remaining: int = Field(default=0, ge=0)
    results: list[ClaimExtractionResult] = Field(default_factory=list)
