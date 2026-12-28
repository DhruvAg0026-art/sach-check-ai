"""Response-level plans, isolated generation drafts and fresh evaluation traces."""
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

from core.adaptive_config import Limits, Usage
from core.repair_config import RepairSettings
from schemas.claim import ClaimExtractionModelMetadata, ClaimExtractionReport, ClaimSourceProvenance
from schemas.credibility import EvidenceRetrievalReportInput, SourceAssessmentReport
from schemas.prompt import RequestDiagnostic
from schemas.target import Completeness, completion, TargetExecution, TargetRequestDiagnostic, TargetModelConfiguration
from schemas.verification import VerificationReport

Action = Literal["no_change", "correct", "qualify", "clarify", "abstain", "human_review_required"]
Status = Literal["improvement_supported_by_evidence", "unchanged", "regression_detected",
                 "inconclusive", "not_comparable", "repair_not_required"]


def uid():
    return str(uuid4())


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Inputs(Record):
    target: TargetExecution
    extraction: ClaimExtractionReport
    retrieval: EvidenceRetrievalReportInput
    assessment: SourceAssessmentReport
    verification: VerificationReport
    arena_run_id: str | None = None
    synthetic: bool = False


class Passage(Record):
    evidence_id: str
    url: str
    quote: str
    start: int
    end: int

    @field_serializer("start", "end")
    def public_offset(self, offset: int) -> int | None:
        # The public report projection can withhold these. Stored passages require integers.
        return offset

    content_type: str
    content_sha256: str
    relationship: str
    integrity_issues: list[str]
    jurisdiction: str | None
    effective_date: str | None
    expiration_date: str | None
    policy_version: str | None


class Decision(Record):
    claim_id: str
    action: Action
    reason: str
    start: int | None
    end: int | None
    original_span: str | None
    claim_text: str
    verdict: str
    provisional: str | None
    evidence_ids: list[str]
    passages: list[Passage]
    conflicts: list[str]
    qualifications: list[str]
    numbers: list[str]
    original_extraction_review: str
    verifier_requested_model: str | None = None
    verifier_actual_model: str | None = None
    citation_statuses: dict[str, str] = Field(default_factory=dict)
    replacement: str | None = None
    review_required: bool = True


class Citation(Record):
    ref: str = Field(min_length=1, max_length=200)
    quote: str = Field(min_length=1, max_length=2000)


class ModelCitation(Record):
    ref: str = Field(min_length=1, max_length=200)
    # Older provider responses may also include an excerpt.
    quote: str | None = Field(default=None, min_length=1, max_length=2000)


class ModelDraft(Record):
    answer: str = Field(min_length=1, max_length=100000)
    citations: list[ModelCitation] = Field(max_length=40)


class Draft(Record):
    answer: str = Field(min_length=1, max_length=100000)
    citations: list[Citation] = Field(max_length=40)


class Retest(Record):
    execution_id: str = Field(default_factory=uid)
    intervention: str
    requested_model_id: str
    actual_model_id: str | None = None
    configuration: TargetModelConfiguration
    response: str | None = None
    finish_reason: str | None = None
    completeness: Completeness = 'unknown'
    @model_validator(mode="after")
    def derive_completeness(self):
        derived = completion(self.finish_reason)
        if derived != 'unknown':
            self.completeness = derived
        return self

    identity_match: bool = False
    settings_match: bool = False
    changed_context: Literal[True] = True
    latency_seconds: float = 0
    diagnostics: list[TargetRequestDiagnostic] = Field(default_factory=list)


class Comparison(Record):
    status: Status = "inconclusive"
    original_claim_ids: list[str] = Field(default_factory=list)
    revised_claim_ids: list[str] = Field(default_factory=list)
    corrected: dict[str, str] = Field(default_factory=dict)
    unchanged: dict[str, str] = Field(default_factory=dict)
    removed: list[str] = Field(default_factory=list)
    introduced: list[str] = Field(default_factory=list)
    unsupported: list[str] = Field(default_factory=list)
    preserved_qualifications: list[str] = Field(default_factory=list)
    language_changed: bool = False
    eligible: bool = False


class RepairReport(Record):
    live_synthetic_fixture: bool = False
    repair_run_id: str = Field(default_factory=uid)
    repair_id: str = Field(default_factory=uid)
    original_execution_id: str
    original_response: str
    original_question: str
    original_target: TargetExecution
    original_provenance: ClaimSourceProvenance
    original_extraction_model: ClaimExtractionModelMetadata
    source_ids: dict[str, str]
    response_sha256: str
    mode: Literal["A", "B"]
    synthetic: bool
    exploratory: bool
    settings: RepairSettings
    limits: Limits
    usage: Usage
    attempts_before: dict[str, int]
    attempts: dict[str, int] = Field(default_factory=dict)
    plan: list[Decision]
    requested_model_id: str | None = None
    actual_model_id: str | None = None
    generation_latency_seconds: float = 0
    diagnostics: list[RequestDiagnostic] = Field(default_factory=list)
    raw_generated_response: str | None = None
    model_citations: list[ModelCitation] = Field(default_factory=list)
    resolved_evidence_refs: dict[str, str] = Field(default_factory=dict)
    citation_origin: Literal["python_grounded_plan"] | None = None
    draft: Draft | None = None
    local_checks_passed: bool | None = None
    validated_output: Draft | None = None
    retest: Retest | None = None
    extraction: ClaimExtractionReport | None = None
    retrieval: EvidenceRetrievalReportInput | None = None
    assessment: SourceAssessmentReport | None = None
    verification: VerificationReport | None = None
    evidence_links: dict[str, str] = Field(default_factory=dict)
    comparison: Comparison = Field(default_factory=Comparison)
    validation_issues: list[str] = Field(default_factory=list)
    validation: str = "pending"
    review_status: str = "human_review_required"
    benchmark_eligible: Literal[False] = False
    stop_reason: str = "running"
