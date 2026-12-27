"""Structured schemas for target executions and reproducible experiments."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from schemas.prompt import (
    AdversarialPrompt,
    AttackEffectivenessStatus,
    AttackType,
    Difficulty,
    EvidenceStatus,
    Language,
    QualityStatus,
    RequestDiagnostic,
    SemanticValidity,
)


class ExecutionType(str, Enum):
    BASELINE = "baseline"
    ADVERSARIAL = "adversarial"


class ExecutionStatus(str, Enum):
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
            generation_latency_seconds=prompt.request_duration_seconds,
            generation_attempt_count=prompt.attempt_count,
            generation_request_diagnostics=prompt.request_diagnostics,
            semantic_request_diagnostics=semantic_diagnostics,
        )


class PromptCandidate(BaseModel):
    """A Module 1 prompt plus its report eligibility and provenance."""

    model_config = ConfigDict(extra="forbid")

    prompt: AdversarialPrompt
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
    status: ExecutionStatus
    error_category: str | None = None
    request_diagnostics: list[TargetRequestDiagnostic] = Field(
        default_factory=list
    )
    prompt_provenance: PromptProvenance | None = None
    experimental_candidate: bool = False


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
    same_target_settings: bool = True
    comparison_note: str = (
        "Baseline and adversarial prompts use separate stateless requests. "
        "Differences must not be attributed to the attack when languages differ."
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
    same_as_attacker_model: bool = False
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
