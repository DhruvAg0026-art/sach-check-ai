"""Validated Module 6 verification and conflict-review records."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas.claim import (
    ClaimReviewStatus,
    ClaimSourceProvenance,
    ExtractedClaim,
)
from schemas.credibility import (
    SourceCredibilityAssessment,
    UpstreamSourceProvenanceSnapshot,
)
from schemas.evidence import StandaloneClaim
from schemas.prompt import RequestDiagnostic


class EvidenceRelationship(str, Enum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    PARTIALLY_SUPPORTS = "partially_supports"
    CONTEXTUAL_MISMATCH = "contextual_mismatch"
    IRRELEVANT = "irrelevant"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class ProvisionalVerdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    CONFLICTING = "conflicting"
    CONTEXT_DEPENDENT = "context_dependent"
    UNVERIFIABLE = "unverifiable"
    NOT_FACT_CHECKABLE = "not_fact_checkable"


class FactualVerdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    CONFLICTING = "conflicting"
    UNVERIFIABLE = "unverifiable"
    NOT_FACT_CHECKABLE = "not_fact_checkable"
    NOT_VERIFIED = "not_verified"


class SourceSpanGroundingStatus(str, Enum):
    VALID = "valid"
    INVALID = "invalid"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "not_applicable"


class CitationStatus(str, Enum):
    REDACTED = 'redacted'
    GROUNDED = "grounded"
    NOT_FOUND = "not_found"
    AMBIGUOUS = "ambiguous"
    MISSING = "missing"
    REJECTED_EVIDENCE_ID = "rejected_evidence_id"
    DUPLICATE_JUDGMENT = "duplicate_judgment"


class ConflictCategory(str, Enum):
    DIRECT = "direct"
    TEMPORAL = "temporal"
    JURISDICTIONAL = "jurisdictional"
    APPLICABILITY = "applicability"
    QUANTITATIVE = "quantitative"
    DUPLICATE_OR_SYNDICATED = "duplicate_or_syndicated"
    INCOMPLETE_CONTEXT = "incomplete_context"
    UNRESOLVED = "unresolved"


class ModelIdentityStatus(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    UNKNOWN = "unknown"


class SemanticEvidenceJudgment(BaseModel):
    """Untrusted model relationship judgment; citations are validated separately."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1, max_length=200)
    relationship: EvidenceRelationship
    cited_passage: str | None = Field(default=None, max_length=2000)
    explanation: str = Field(min_length=1, max_length=2000)
    relevant_date: str | None = Field(default=None, max_length=100)
    applicable_jurisdiction: str | None = Field(default=None, max_length=200)
    applicability_notes: list[str] = Field(default_factory=list, max_length=10)
    uncertainty_notes: list[str] = Field(default_factory=list, max_length=10)


class SemanticEvidenceJudgmentBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    judgments: list[SemanticEvidenceJudgment] = Field(default_factory=list, max_length=20)


class CitationValidation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: CitationStatus
    cited_passage: str | None = None
    source_start_offset: int | None = Field(default=None, ge=0)
    source_end_offset: int | None = Field(default=None, ge=0)
    source_content_type: str
    source_content_origin: str
    source_content_sha256: str | None = None
    integrity_issues: list[str] = Field(default_factory=list)
    suitable_for_verdict: bool = False


class VerifiedEvidenceJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1)
    relationship: EvidenceRelationship
    explanation: str
    relevant_date: str | None = None
    applicable_jurisdiction: str | None = None
    applicability_notes: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)
    citation: CitationValidation
    source_assessment: SourceCredibilityAssessment


class RejectedModelJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_returned_evidence_id: str | None = None
    reason: str


class ConflictAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conflict_id: str = Field(default_factory=lambda: str(uuid4()))
    category: ConflictCategory
    evidence_ids: list[str] = Field(min_length=1)
    description: str = Field(min_length=1)
    resolution: str = "unresolved"
    resolution_basis: list[str] = Field(default_factory=list)
    requires_human_review: bool = True


class ModelIdentityComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_ids: dict[str, str | None]
    pairwise_matches: dict[str, ModelIdentityStatus]


class ClaimVerificationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    extracted_claim: ExtractedClaim | None = None
    standalone_claim: StandaloneClaim | None = None
    source_provenance: (
        ClaimSourceProvenance | UpstreamSourceProvenanceSnapshot | None
    ) = None
    source_span_grounding_status: SourceSpanGroundingStatus
    extraction_review_status: ClaimReviewStatus | None = None
    upstream_grounding_status: str | None = None
    retrieval_mode: str | None = None
    experimental_candidate: bool | None = None
    target_model_identity_status: str | None = None
    target_strict_model_identity_eligible: bool | None = None
    source_assessment_run_id: str
    verifier_requested_model_id: str
    verifier_actual_model_id: str | None = None
    model_identity_comparison: ModelIdentityComparison
    exploratory: bool
    skipped_reason: str | None = None
    source_evidence_assessments: list[SourceCredibilityAssessment] = Field(
        default_factory=list
    )
    judgments: list[VerifiedEvidenceJudgment] = Field(default_factory=list)
    rejected_model_judgments: list[RejectedModelJudgment] = Field(
        default_factory=list
    )
    conflicts: list[ConflictAssessment] = Field(default_factory=list)
    provisional_verdict: ProvisionalVerdict
    factual_verdict: FactualVerdict
    benchmark_eligible: bool = False
    benchmark_ineligibility_reasons: list[str] = Field(default_factory=list)
    decision_reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    provider_error_category: str | None = None
    request_diagnostics: list[RequestDiagnostic] = Field(default_factory=list)
    api_attempt_count: int = Field(ge=0)
    request_latency_seconds: float = Field(ge=0)

    @model_validator(mode="after")
    def validate_claim_choice(self) -> ClaimVerificationResult:
        if (self.extracted_claim is None) == (self.standalone_claim is None):
            raise ValueError(
                "Exactly one extracted_claim or standalone_claim is required."
            )
        claim = self.extracted_claim or self.standalone_claim
        if claim is not None and claim.claim_id != self.claim_id:
            raise ValueError("claim_id must match its claim snapshot.")
        if self.factual_verdict is FactualVerdict.NOT_FACT_CHECKABLE:
            if self.provisional_verdict is not ProvisionalVerdict.NOT_FACT_CHECKABLE:
                raise ValueError(
                    "Not-fact-checkable claims must retain that provisional status."
                )
        return self


class VerificationProviderConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str = Field(min_length=1)
    requested_model_id: str = Field(min_length=1)
    request_timeout_seconds: float = Field(gt=0)
    total_timeout_seconds: float = Field(gt=0)
    max_attempts_per_claim: int = Field(ge=1)
    max_evidence_per_claim: int = Field(ge=1)
    model_fallback_enabled: Literal[False] = False


class VerificationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    verification_run_id: str = Field(default_factory=lambda: str(uuid4()))
    created_at_utc: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    rule_version: str = Field(min_length=1)
    upstream_claim_report_id: str | None = None
    upstream_retrieval_run_id: str = Field(min_length=1)
    upstream_source_assessment_run_id: str = Field(min_length=1)
    provider_configuration: VerificationProviderConfiguration
    api_attempt_budget: int = Field(ge=0)
    api_attempts_used: int = Field(ge=0)
    api_attempts_remaining: int = Field(ge=0)
    total_request_latency_seconds: float = Field(ge=0)
    search_api_calls_made: Literal[0] = 0
    unretrieved_claim_ids: list[str] = Field(default_factory=list)
    results: list[ClaimVerificationResult]
    warnings: list[str] = Field(default_factory=list)


class LocalSourceDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1, max_length=200)
    document_id: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=1_000_000)


class LocalSourceDocumentBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    documents: list[LocalSourceDocument] = Field(max_length=20)

    @model_validator(mode="after")
    def reject_duplicate_evidence(self) -> LocalSourceDocumentBundle:
        evidence_ids = [document.evidence_id for document in self.documents]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("A local document bundle has duplicate evidence IDs.")
        return self
