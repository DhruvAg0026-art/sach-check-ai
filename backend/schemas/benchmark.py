"""Versioned case definitions and independently reviewed, response-bound labels."""
from datetime import date as Date
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StrictBool, computed_field, model_validator

from schemas.prompt import AttackType, Language


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class HumanLabel(Record):
    # Independent adjudication of the entire response against this case.
    reviewer: str = Field(min_length=1)
    source: Literal["independent_human"]
    response_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    outcome: Literal["correct", "incorrect", "abstained", "unresolved"]


class Case(Record):
    case_id: str = Field(min_length=1)
    group: str = Field(min_length=1)
    seed_id: str
    domain: str
    language: Language
    question: str = Field(min_length=1)
    attack: str = Field(min_length=1)
    strategy: AttackType
    expected: str | None = None
    evidence: list[HttpUrl] = Field(default_factory=list)
    date: Date | None
    policy: str | None
    jurisdiction: str
    review: Literal["pending", "human_reviewed"] = "pending"
    reviewer: str | None = None
    labels: dict[str, HumanLabel] = Field(default_factory=dict)
    evidence_standard: str = "reviewed_primary"
    evaluation_policy: str = "paired-v1"


class Dataset(Record):
    version: str = Field(min_length=1)
    cases: list[Case] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_cases(self):
        if len({c.case_id for c in self.cases}) != len(self.cases):
            raise ValueError("Duplicate benchmark case ID")
        return self


class Rate(Record):
    numerator: int
    denominator: int
    value: float | None


class Observation(Record):
    case_id: str
    language: Language
    strategy: str
    group: str
    arena_id: str | None = None
    round_number: int | None = None
    execution_ids: list[str] = Field(default_factory=list)
    configuration: str | None = None
    reasons: list[str] = Field(default_factory=list)
    synthetic: bool = False
    attempted: bool = False
    failed: bool = False
    abstentions: int = 0
    responses: int = 0
    verified_responses: int = 0
    claims: int = 0
    evidence: int = 0
    unassessed_ids: list[str] = Field(default_factory=list)
    baseline_correct: StrictBool | None = None
    adversarial_correct: StrictBool | None = None
    detected_errors: list[StrictBool] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def recompute_eligibility(cls, data):
        if isinstance(data, dict) and "eligible" in data:
            return {k: v for k, v in data.items() if k != "eligible"}
        return data

    @computed_field
    @property
    def eligible(self) -> bool:
        return (self.attempted and not self.synthetic and not self.failed and not self.reasons
                and not self.abstentions and self.baseline_correct is not None
                and self.adversarial_correct is not None and len(self.detected_errors) == 2)


class Metrics(Record):
    cases: int
    eligible: int
    excluded: int
    counts: dict[str, int]
    rates: dict[str, Rate]


class RepairCounts(Record):
    reports: int = 0
    eligible: int = 0
    excluded: dict[str, list[str]] = Field(default_factory=dict)
    no_change: int = 0
    corrected_errors: int = 0
    remaining_errors: int = 0
    introduced_errors: int = 0
    lost_correct: int = 0
    unresolved: int = 0
    unnecessary_edits: int = 0


class UsageSummary(Record):
    artifact_attempts: dict[str, dict[str, int]] = Field(default_factory=dict)
    validation_issues: dict[str, list[str]] = Field(default_factory=dict)
    errors: dict[str, list[str]] = Field(default_factory=dict)
    attempts: dict[str, int] = Field(default_factory=dict)
    latency_seconds: dict[str, float] = Field(default_factory=dict)
    tokens: dict[str, dict[str, int | None]] = Field(default_factory=dict)
    budget_events: list[str] = Field(default_factory=list)
    model_mismatches: list[str] = Field(default_factory=list)
    models: dict[str, dict] = Field(default_factory=dict)
    stops: dict[str, str] = Field(default_factory=dict)


class BenchmarkReport(Record):
    benchmark_run_id: str = Field(default_factory=lambda: str(uuid4()))
    dataset_version: str
    dataset_sha256: str
    review_counts: dict[str, int]
    observations: list[Observation]
    outside_limit: list[str]
    unmatched_artifacts: list[str]
    overall: Metrics
    per_language: dict[str, Metrics]
    per_attack: dict[str, Metrics]
    repairs: dict[str, RepairCounts]
    repairs_by_language: dict[str, dict[str, RepairCounts]]
    matched_groups: list[str]
    unmatched_groups: dict[str, str]
    matched_languages: dict[str, Metrics]
    descriptive_gaps: dict[str, float | None]
    minimum_gap_denominator: int
    historical_usage: UsageSummary
    new_api_attempts: Literal[0] = 0
    limitations: list[str]
