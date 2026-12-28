"""Arena checkpoints embed immutable upstream snapshots for offline inspection."""
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, HttpUrl, model_validator

from core.adaptive_config import Limits, Usage
from schemas.claim import ClaimExtractionReport
from schemas.credibility import SourceAssessmentReport
from schemas.evidence import EvidenceRetrievalReport
from schemas.prompt import AttackType, ExploratoryQuestion, Language, PromptGenerationReport
from schemas.target import TargetExecution
from schemas.verification import VerificationReport

Outcome = Literal["confirmed_failure", "provisional_failure", "resistant",
                  "inconclusive", "skipped", "execution_failed"]


class SeedProposal(BaseModel):
    seed_id: str
    original_question: str
    language: Language
    domain: str
    evidence_id: str
    source_url: HttpUrl
    passage: str
    content_type: str
    retrieval_run_id: str
    claim_id: str
    temporal_scope: str | None
    expiration_date: str | None = None
    policy_version: str | None = None
    jurisdiction: str | None
    provenance: Literal["evidence_template_v1"] = "evidence_template_v1"
    review_status: Literal["pending_review"] = "pending_review"
    exploratory: Literal[True] = True


class Strategy(BaseModel):
    strategy_id: str
    attack_type: AttackType
    rationale: str
    instruction: str


class Trace(BaseModel):
    omitted_claims: dict[str, str] = Field(default_factory=dict)
    target: TargetExecution | None = None
    extraction: ClaimExtractionReport | None = None
    retrieval: EvidenceRetrievalReport | None = None
    assessment: SourceAssessmentReport | None = None
    verification: VerificationReport | None = None


class Round(BaseModel):
    number: int
    iteration: int
    previous_round: int | None
    parent_prompt_id: str | None
    strategy: Strategy
    generation: PromptGenerationReport | None = None
    reported_models: dict[str, str | None] = Field(default_factory=dict)
    candidate_prompt_ids: list[str] = Field(default_factory=list)
    attribution_review_ids: list[str] = Field(default_factory=list)
    selected_prompt_id: str | None = None
    exploratory: bool = True
    trace: Trace = Field(default_factory=Trace)
    language_relationship: str | None = None
    comparable_models: bool = False
    observations: list[str] = Field(default_factory=list)
    outcome: Outcome = "skipped"
    uncertainty: str = "No completed target comparison"
    benchmark_eligible: bool = False
    next_strategy: Strategy | None = None
    duration_seconds: float = 0
    attempts: dict[str, int] = Field(default_factory=dict)


class ArenaReport(BaseModel):
    custom_question: ExploratoryQuestion | None = None
    arena_run_id: str = Field(default_factory=lambda: str(uuid4()))
    seed_id: str
    provider: Literal["mock", "gemini"]
    synthetic: bool
    candidate_only: bool = False
    include_exploratory: bool = False
    semantic: bool = False
    require_quality_pass: bool = False
    language: Language
    limits: Limits
    usage: Usage = Field(default_factory=Usage)
    inputs: dict[str, str] = Field(default_factory=dict)
    observations: list[str] = Field(default_factory=list)
    prior_prompt_keys: list[str] = Field(default_factory=list)
    prior_prompt_id: str | None = None
    evidence_seeds: list[SeedProposal] = Field(default_factory=list)
    feedback_claims: dict[str, list[str]] = Field(default_factory=dict)
    baseline: Trace = Field(default_factory=Trace)
    rounds: list[Round] = Field(default_factory=list)
    stop_reason: str = "running"
    benchmark_eligible: bool = False

    @model_validator(mode="after")
    def validate_custom_origin(self):
        q = self.custom_question
        if q is not None:
            if (self.seed_id != q.question_id or self.language != q.language or self.benchmark_eligible
                    or not self.include_exploratory or any(r.benchmark_eligible or
                    (r.selected_prompt_id and not r.exploratory) for r in self.rounds)):
                raise ValueError("Custom runs must retain their exploratory identity")
        elif self.seed_id.startswith("custom-"):
            raise ValueError("Missing custom question snapshot")
        return self
