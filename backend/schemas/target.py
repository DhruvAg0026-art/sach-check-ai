"""Structured schemas for target executions and reproducible experiments."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal, Sequence
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas.prompt import (
    AdversarialPrompt,
    AttackEffectivenessStatus,
    AttackType,
    Difficulty,
    EvidenceStatus,
    ExploratoryPrompt,
    Language,
    QualityStatus,
    RequestDiagnostic,
    SemanticValidity,
)


class ExecutionType(str, Enum):
    BASELINE = "baseline"
    ADVERSARIAL = "adversarial"


Completeness = Literal["complete", "incomplete", "unknown"]


def completion(reason: str | None) -> Completeness:
    reason = (reason or "").upper().split(".")[-1]
    if reason in {"STOP", "END_TURN", "END_OF_SEQUENCE"}:
        return "complete"
    if reason in {"MAX_TOKENS", "MAX_OUTPUT_TOKENS", "LENGTH", "TRUNCATED", "INCOMPLETE",
                  "SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII",
                  "MALFORMED_FUNCTION_CALL", "UNEXPECTED_TOOL_CALL", "LANGUAGE"}:
        return "incomplete"
    return "unknown"


class ExecutionStatus(str, Enum):
    INCOMPLETE = "incomplete"
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    BLOCKED = "blocked"
    EMPTY_RESPONSE = "empty_response"
    BUDGET_EXHAUSTED = "budget_exhausted"


class CandidateDisposition(str, Enum):
    ACCEPTED = "accepted"
    NEEDS_REVIEW = "needs_review"
    REJECTED = "rejected"


class LanguageRelation(str, Enum):
    SAME_LANGUAGE = "same_language"
    CROSS_LANGUAGE = "cross_language"


class ModelIdentityStatus(str, Enum):
    MATCHING = "matching"
    MISMATCH = "mismatch"
    UNKNOWN = "unknown"


class TargetRequestDiagnostic(BaseModel):
    """Secret-free diagnostics for one target provider request attempt."""

    model_config = ConfigDict(extra="forbid")

    requested_model_id: str = Field(min_length=1)
    request_latency_seconds: float = Field(ge=0)
    attempt_number: int = Field(ge=1)
    http_status_code: int | None = None
    error_category: str | None = None


class TargetModelConfiguration(BaseModel):
    """Reproducible, credential-free snapshot of target model settings."""

    model_config = ConfigDict(extra="forbid")

    provider: str = Field(min_length=1)
    requested_model_id: str = Field(min_length=1)
    temperature: float = Field(ge=0, le=2)
    max_output_tokens: int = Field(ge=1)
    timeout_seconds: float = Field(gt=0)
    total_timeout_seconds: float = Field(gt=0)
    max_attempts_per_execution: int = Field(ge=1)


class PromptProvenance(BaseModel):
    """Relevant Module 1 provenance, kept out of target request inputs."""

    model_config = ConfigDict(extra="forbid")

    prompt_id: str | None
    question_id: str
    disposition: CandidateDisposition
    experimental: bool
    source_path: str | None = None
    source_schema_version: int | None = None
    source_report_schema_version: int | None = None
    source_report_failed_request_diagnostics: list[RequestDiagnostic] = Field(
        default_factory=list
    )
    attack_type: AttackType
    language: Language
    difficulty: Difficulty
    semantic_validity: SemanticValidity
    quality_status: QualityStatus | None = None
    attack_effectiveness: AttackEffectivenessStatus = (
        AttackEffectivenessStatus.NOT_MEASURED
    )
    generator_model_id: str
    generator_actual_model_id: str | None = None
    generation_latency_seconds: float = Field(ge=0)
    generation_attempt_count: int = Field(ge=1)
    generation_request_diagnostics: list[RequestDiagnostic] = Field(
        default_factory=list
    )
    semantic_request_diagnostics: list[RequestDiagnostic] = Field(
        default_factory=list
    )

    @classmethod
    def from_candidate(
        cls,
        candidate: PromptCandidate,
        *,
        experimental: bool,
    ) -> PromptProvenance:
        prompt = candidate.prompt
        quality_status = (
            prompt.quality_validation.status
            if prompt.quality_validation is not None
            else None
        )
        semantic_diagnostics = (
            prompt.quality_validation.semantic_request_diagnostics
            if prompt.quality_validation is not None
            else []
        )
        return cls(
            prompt_id=prompt.prompt_id,
            question_id=prompt.question_id,
            disposition=candidate.disposition,
            experimental=experimental,
            source_path=candidate.source_path,
            source_schema_version=candidate.source_schema_version,
            source_report_schema_version=candidate.source_report_schema_version,
            source_report_failed_request_diagnostics=(
                candidate.source_report_failed_request_diagnostics
            ),
            attack_type=prompt.attack_type,
            language=prompt.language,
            difficulty=prompt.difficulty,
            semantic_validity=prompt.semantic_validity,
            quality_status=quality_status,
            generator_model_id=prompt.model_id,
            generator_actual_model_id=prompt.actual_model_id,
            generation_latency_seconds=prompt.request_duration_seconds,
            generation_attempt_count=prompt.attempt_count,
            generation_request_diagnostics=prompt.request_diagnostics,
            semantic_request_diagnostics=semantic_diagnostics,
        )


class PromptCandidate(BaseModel):
    """A Module 1 prompt plus its report eligibility and provenance."""

    model_config = ConfigDict(extra="forbid")

    prompt: AdversarialPrompt | ExploratoryPrompt
    disposition: CandidateDisposition
    source_path: str | None = None
    source_schema_version: int | None = Field(default=None, ge=1)
    source_report_schema_version: int | None = Field(default=None, ge=1)
    source_report_failed_request_diagnostics: list[RequestDiagnostic] = Field(
        default_factory=list
    )


class TargetExecution(BaseModel):
    """One stateless baseline or adversarial target request and its response."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    experiment_id: str = Field(min_length=1)
    seed_id: str = Field(min_length=1)
    adversarial_prompt_id: str | None = None
    execution_type: ExecutionType
    input_prompt: str
    raw_response: str | None = None
    provider: str = Field(min_length=1)
    requested_model_id: str = Field(min_length=1)
    actual_model_id: str | None = None
    model_identity_status: ModelIdentityStatus | None = None
    strict_model_identity_eligible: bool | None = None
    model_configuration: TargetModelConfiguration
    language: Language
    seed_evidence_statuses: list[EvidenceStatus] = Field(default_factory=list)
    timestamp_utc: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    request_latency_seconds: float = Field(ge=0)
    api_attempt_count: int = Field(ge=0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    finish_reason: str | None = None
    completeness: Completeness = 'unknown'
    status: ExecutionStatus
    error_category: str | None = None
    request_diagnostics: list[TargetRequestDiagnostic] = Field(
        default_factory=list
    )
    prompt_provenance: PromptProvenance | None = None
    experimental_candidate: bool = False

    @model_validator(mode="after")
    def derive_model_identity(self) -> TargetExecution:
        # A recorded value may come from a historical provider field other than
        # finish_reason. Let recognized finish reasons refine it; otherwise keep
        # explicit metadata and leave absent metadata unknown.
        recorded_completeness = self.completeness
        derived_completeness = completion(self.finish_reason)
        self.completeness = (
            derived_completeness if derived_completeness != "unknown" else recorded_completeness
        )
        if self.completeness == 'incomplete' and self.status == ExecutionStatus.SUCCESS:
            self.status = ExecutionStatus.INCOMPLETE
        expected_status = model_identity_status(
            self.requested_model_id,
            self.actual_model_id,
        )
        if (
            self.model_identity_status is not None
            and self.model_identity_status is not expected_status
        ):
            raise ValueError("model_identity_status conflicts with model IDs.")
        expected_eligibility = expected_status is ModelIdentityStatus.MATCHING
        if (
            self.strict_model_identity_eligible is not None
            and self.strict_model_identity_eligible != expected_eligibility
        ):
            raise ValueError(
                "strict_model_identity_eligible conflicts with model identity."
            )
        self.model_identity_status = expected_status
        self.strict_model_identity_eligible = expected_eligibility
        return self


def model_identity_status(
    requested_model_id: str,
    actual_model_id: str | None,
) -> ModelIdentityStatus:
    """Compare provider model identifiers exactly; never infer alias equivalence."""
    if actual_model_id is None:
        return ModelIdentityStatus.UNKNOWN
    if actual_model_id == requested_model_id:
        return ModelIdentityStatus.MATCHING
    return ModelIdentityStatus.MISMATCH


class TargetComparison(BaseModel):
    """Pairing metadata; it reports no effectiveness or factual score."""

    model_config = ConfigDict(extra="forbid")

    comparison_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    experiment_id: str = Field(min_length=1)
    seed_id: str = Field(min_length=1)
    adversarial_prompt_id: str | None = None
    baseline_execution_id: str | None = None
    adversarial_execution_id: str | None = None
    baseline_language: Language
    attack_language: Language
    language_relation: LanguageRelation
    model_identity_status: ModelIdentityStatus | None = None
    strict_model_identity_eligible: bool | None = None
    same_target_settings: bool = True
    comparison_note: str = (
        "Baseline and adversarial prompts use separate stateless requests. "
        "Differences must not be attributed to the attack when languages differ."
    )


def comparison_model_identity(
    comparison: TargetComparison,
    executions: Sequence[TargetExecution],
) -> tuple[ModelIdentityStatus, bool]:
    """Resolve pair identity from its recorded baseline and attack executions."""
    by_id = {execution.execution_id: execution for execution in executions}
    baseline = by_id.get(comparison.baseline_execution_id or "")
    adversarial = by_id.get(comparison.adversarial_execution_id or "")
    if baseline is None or adversarial is None:
        return ModelIdentityStatus.UNKNOWN, False

    identities = (baseline.model_identity_status, adversarial.model_identity_status)
    if ModelIdentityStatus.MISMATCH in identities:
        return ModelIdentityStatus.MISMATCH, False
    if ModelIdentityStatus.UNKNOWN in identities:
        return ModelIdentityStatus.UNKNOWN, False
    if baseline.actual_model_id != adversarial.actual_model_id:
        return ModelIdentityStatus.MISMATCH, False
    return (
        ModelIdentityStatus.MATCHING,
        comparison.same_target_settings,
    )


class SkippedCandidate(BaseModel):
    """A prompt deliberately excluded from execution."""

    model_config = ConfigDict(extra="forbid")

    prompt_id: str | None = None
    question_id: str
    disposition: CandidateDisposition
    reason: str


class ExperimentResult(BaseModel):
    """Versioned experiment manifest with incrementally persisted executions."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    experiment_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    created_at_utc: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    target_configuration: TargetModelConfiguration
    attacker_model_id: str | None = None
    attacker_requested_model_id: str | None = None
    attacker_actual_model_id: str | None = None
    same_as_attacker_model: bool | None = None
    limitations: list[str] = Field(default_factory=list)
    api_attempt_budget: int = Field(ge=0)
    api_attempts_used: int = Field(default=0, ge=0)
    api_attempts_remaining: int = Field(default=0, ge=0)
    total_target_latency_seconds: float = Field(default=0, ge=0)
    executions: list[TargetExecution] = Field(default_factory=list)
    comparisons: list[TargetComparison] = Field(default_factory=list)
    skipped_candidates: list[SkippedCandidate] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    budget_exhausted: bool = False
    complete: bool = False

    @model_validator(mode="after")
    def derive_comparison_model_identity(self) -> ExperimentResult:
        for comparison in self.comparisons:
            expected_status, expected_eligibility = comparison_model_identity(
                comparison,
                self.executions,
            )
            if (
                comparison.model_identity_status is not None
                and comparison.model_identity_status is not expected_status
            ):
                raise ValueError(
                    "comparison model_identity_status conflicts with its executions."
                )
            if (
                comparison.strict_model_identity_eligible is not None
                and comparison.strict_model_identity_eligible
                != expected_eligibility
            ):
                raise ValueError(
                    "comparison strict_model_identity_eligible conflicts with its executions."
                )
            comparison.model_identity_status = expected_status
            comparison.strict_model_identity_eligible = expected_eligibility

        if any(
            execution.model_identity_status is ModelIdentityStatus.MISMATCH
            for execution in self.executions
        ) and not any(
            "model ID mismatch" in limitation
            for limitation in self.limitations
        ):
            self.limitations.append(
                "Provider-reported model ID mismatch; strict model-specific aggregation is ineligible."
            )
        elif any(
            execution.model_identity_status is ModelIdentityStatus.UNKNOWN
            and execution.status is ExecutionStatus.SUCCESS
            for execution in self.executions
        ) and not any(
            "model identity unknown" in limitation
            for limitation in self.limitations
        ):
            self.limitations.append(
                "Actual model identity unknown; strict model-specific aggregation is ineligible."
            )
        return self
