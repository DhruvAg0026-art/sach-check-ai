import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

from core.api_config import ApiConfig
from schemas.adaptive import ArenaReport
from schemas.benchmark import BenchmarkReport
from schemas.prompt import CustomQuestionInput, Language
from schemas.repair import RepairReport
from schemas.verification import VerificationReport

Operation = Literal["arena", "verification", "repair", "benchmark"]
Mode = Literal["mock", "saved", "live"]
ReportId = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]
SeedId = Annotated[str, Field(pattern="^[a-z0-9_-]{1,100}$")]
JobId = Annotated[str, Field(pattern="^[a-f0-9]{32}$")]


class Error(BaseModel):
    error: str


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Capabilities(BaseModel):
    modes: list[Mode] = ["mock", "saved", "live"]
    languages: list[Language] = list(Language)
    operations: list[Operation] = ["arena", "verification", "repair", "benchmark"]
    custom_questions: bool = True
    direct_repair_ready: bool = False
    assisted_retest_ready: bool = False
    max_rounds: int = 3
    max_request_bytes: int = 16384
    live_llm_provider: Literal["gemini", "groq"] = "gemini"
    providers_configured: dict[str, bool]
    live_ready: dict[Operation, bool]
    limits: ApiConfig


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Replay(RequestModel):
    """Return an existing report unchanged."""
    mode: Literal["saved"]
    report_id: ReportId


class Run(RequestModel):
    mode: Literal["mock", "live"] = "mock"
    max_gemini_attempts: int = Field(0, ge=0, strict=True)
    max_search_attempts: int = Field(0, ge=0, strict=True)
    max_seconds: int = Field(120, gt=0, strict=True)

    @model_validator(mode="after")
    def budgets(self):
        if self.mode == "mock" and (self.max_search_attempts or self.max_gemini_attempts):
            raise ValueError("Offline only")
        if self.mode == "live" and not self.max_gemini_attempts:
            raise ValueError("Explicit live budget required")
        return self


class ArenaRun(Run):
    seed_id: SeedId | None = None
    custom_question: CustomQuestionInput | None = None
    language: Language | None = None
    max_rounds: int = Field(1, ge=1, le=3, strict=True)
    max_claims_per_response: int = Field(1, ge=1, le=5, strict=True)

    @model_validator(mode="after")
    def question_source(self):
        if (self.seed_id is None) == (self.custom_question is None):
            raise ValueError("Select one question source")
        return self


class TraceRun(Run):
    """Select a completed execution in an arena report. Defaults to its baseline."""
    arena_report_id: ReportId
    execution_id: str | None = Field(None, pattern="^[a-zA-Z0-9_-]{1,100}$")


class RepairRun(TraceRun):
    repair_mode: Literal["A", "B"] = "A"


class BenchmarkRun(RequestModel):
    mode: Literal["mock", "saved"] = "mock"
    arena_ids: list[ReportId] = Field(default_factory=list, max_length=12)
    repair_ids: list[ReportId] = Field(default_factory=list, max_length=12)
    max_cases: int | None = Field(None, ge=1, le=100, strict=True)


class Job(BaseModel):
    job_id: JobId = Field(default_factory=lambda: uuid4().hex)
    operation: Operation
    mode: Mode
    status: Literal["queued", "running", "completed", "partial", "failed", "cancelling", "cancelled"] = "queued"
    stage: str | None = None
    completed_stages: list[str] = []
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    elapsed_seconds: float = 0
    error: str | None = None
    gemini_attempts: int = 0
    tavily_attempts: int = 0
    report_ids: list[ReportId] = []
    cancellation_requested: bool = False
    request_may_be_in_flight: bool = False


class ReportInfo(BaseModel):
    report_id: ReportId
    operation: Operation


class Report(ReportInfo):
    data: ArenaReport | VerificationReport | RepairReport | BenchmarkReport

    @field_serializer("data", mode="wrap")
    def public_data(self, value, handler):
        text_hidden = False

        def scrub(item, field=None):
            nonlocal text_hidden
            if isinstance(item, dict):
                return {scrub(k): scrub(v, k) for k, v in item.items()}
            if isinstance(item, list):
                return [scrub(v) for v in item]
            if field == "source_path" and item:
                return "[local path withheld]"
            if isinstance(item, str) and re.search(
                r"(?i)(?:\b[a-z]:[\\/]|\\\\|file://|(?:^|[\s'\"(])/(?![/\s])|"
                r"\b(?:generated_\w+|backend)[\\/])", item
            ):
                text_hidden = True
                return "[local path withheld]"
            return item
        def hide_offsets(item):
            # Source strings and offsets can be in different nested snapshots.
            if isinstance(item, list):
                for child in item:
                    hide_offsets(child)
            if isinstance(item, dict):
                for key in ("source_start_offset", "source_end_offset"):
                    if key in item:
                        item[key] = None
                if "source_span_valid" in item:
                    item["source_span_valid"] = False
                if "source_span_status" in item:
                    item["source_span_status"] = "redacted"
                if "cited_passage" in item:
                    item["status"] = "redacted"
                    item["suitable_for_verdict"] = False
                if "quote" in item and "start" in item and "end" in item:
                    item["start"] = item["end"] = None
                for child in item.values():
                    hide_offsets(child)

        data = scrub(handler(value))
        if text_hidden:
            hide_offsets(data)
        return data
