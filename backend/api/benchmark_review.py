"""Local, schema-checked access to frozen benchmark cases and human review files."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import tempfile
import threading
from datetime import date, datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from dotenv import dotenv_values

from core.adaptive_config import Limits
from core.api_config import ROOT
from engines.benchmark_engine import evaluate
from engines.fixed_benchmark import freeze_case
from engines.response_robustness import evaluate_response_robustness, review_pair
from engines.reviewed_benchmark import (
    ClaimWorksheet,
    SourceCapture,
    SourceWorksheet,
    approved_case,
    claim_kind,
    fingerprint,
    prepare_claims,
    run_capture,
)
from run_benchmark_adjudication import Worksheet, import_decisions, prepare
from schemas.adaptive import ArenaReport
from schemas.benchmark import Case, Dataset
from schemas.claim import ExtractedClaim
from schemas.fixed_benchmark import case_fingerprint
from schemas.target import TargetExecution

MAX_ARTIFACT_BYTES = 16 * 1024 * 1024
DATE_FORMAT = "%Y%m%dT%H%M%S%fZ"


class ReviewEvidence(BaseModel):
    evidence_id: str
    claim_id: str | None = None
    url: str
    title: str | None = None
    excerpt: str | None = None
    content_sha256: str | None = None
    retrieved_at: datetime | None = None
    assessment_status: str | None = None
    source_relationship: str | None = None


class ReviewExecution(BaseModel):
    execution_id: str | None = None
    status: str
    prompt: str
    response: str | None = None
    completeness: str | None = None
    requested_model_id: str | None = None
    actual_model_id: str | None = None
    model_configuration: dict | None = None
    api_attempt_count: int = 0
    error_category: str | None = None
    http_status_codes: list[int] = Field(default_factory=list)
    target_http_status_codes: list[int] = Field(default_factory=list)
    extraction_http_status_codes: list[int] = Field(default_factory=list)
    extraction_status: str
    extraction_error: str | None = None
    claims: list[ExtractedClaim] = Field(default_factory=list)
    evidence: list[ReviewEvidence] = Field(default_factory=list)


class ReviewCapture(BaseModel):
    arena_run_id: str
    capture_sha256: str
    provider: str
    synthetic: bool
    stop_reason: str
    baseline: ReviewExecution
    adversarial: ReviewExecution


class ReviewSource(BaseModel):
    approved: bool
    url: str
    title: str | None = None
    captured_at: datetime | None = None
    page_sha256: str | None = None
    capture_sha256: str | None = None
    decision_sha256: str | None = None
    passage: str | None = None
    reviewer: str | None = None
    reviewed_on: date | None = None
    rationale: str | None = None


class ReviewCase(BaseModel):
    case_id: str
    case: Case
    topic: str
    language: str
    source: ReviewSource | None = None
    capture: ReviewCapture | None = None
    source_review_status: Literal["reviewed", "pending", "missing"]
    capture_status: Literal["complete", "partial", "missing"]
    extraction_status: Literal["complete", "partial", "missing"]
    verification_status: Literal["complete", "pending", "blocked", "missing"]
    answer_review_status: Literal["reviewed", "pending", "missing", "failed"]
    claim_review_status: Literal["reviewed", "pending", "missing", "failed"]
    answer_worksheet: Worksheet | None = None
    answer_file_sha256: str | None = None
    claim_worksheet: ClaimWorksheet | None = None
    claim_file_sha256: str | None = None


class LiveTargetConfiguration(BaseModel):
    provider: str
    target_model_id: str | None = None
    extraction_model_id: str | None = None
    max_output_tokens: int | None = None


class ReviewDashboard(BaseModel):
    dataset_version: str
    dataset_sha256: str
    cases: list[ReviewCase]
    live_enabled: bool = False
    live_target_configuration: LiveTargetConfiguration
    warnings: list[str] = Field(default_factory=list)


class BenchmarkMetricsResponse(BaseModel):
    dataset_version: str
    sample_size: int
    target_model_factual_accuracy: dict[str, dict]
    sach_check_verification_performance: dict[str, object]
    coverage: dict[str, object]
    language_performance: dict[str, object]
    reviewed_claim_coverage: int
    model_configurations: list[dict]
    reviewed_pairs: list[dict]
    limitations: list[str]


class AnswerSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_file_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    worksheet: Worksheet


class ClaimSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_file_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    worksheet: ClaimWorksheet


class WorksheetGeneration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer_worksheets: int
    claim_worksheets: int
    already_present: int
    unavailable: int


class BenchmarkAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["pending", "resume_failed"]
    confirm_live: StrictBool
    max_attempts_per_case: int = Field(ge=6, le=20, strict=True)
    max_seconds_per_case: int = Field(ge=30, le=600, strict=True)
    case_ids: list[str] = Field(default_factory=list, max_length=15)


class BenchmarkRunStatus(BaseModel):
    run_id: str
    action: str
    status: Literal["queued", "running", "completed", "partial", "failed"]
    total_cases: int
    completed_cases: int
    current_case_id: str | None = None
    current_stage: str | None = None
    api_attempts: int = 0
    cumulative_case_attempts: int = 0
    diagnostics: list[dict] = Field(default_factory=list)
    started_at: datetime
    finished_at: datetime | None = None


class BenchmarkReviewStore:
    """Keep benchmark review data local to the configured backend root."""

    def __init__(self, root: Path = ROOT, dataset_path: Path | None = None, *, live_enabled=False):
        self.root = root.resolve()
        self.dataset_path = (dataset_path or ROOT / "data" / "benchmark_cases.json").resolve()
        self.live_enabled = live_enabled
        self._lock = threading.RLock()
        self._dashboard_warnings: list[str] = []
        self._run_lock = threading.RLock()
        self._runs: dict[str, BenchmarkRunStatus] = {}
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="benchmark-review")
        self._active_run: str | None = None

    @staticmethod
    def _sha(raw: bytes) -> str:
        return hashlib.sha256(raw).hexdigest()

    @staticmethod
    def _live_target_configuration() -> LiveTargetConfiguration:
        settings = {**dotenv_values(ROOT / ".env"), **os.environ}
        target_model = (settings.get("TARGET_MODEL") or "").strip() or None
        extraction_model = (settings.get("CLAIM_EXTRACTION_MODEL") or "").strip() or target_model
        try:
            max_output_tokens = int(settings.get("TARGET_MAX_OUTPUT_TOKENS") or "1024")
        except (TypeError, ValueError):
            max_output_tokens = None
        return LiveTargetConfiguration(
            provider=(settings.get("LLM_PROVIDER") or "gemini").strip().lower(),
            target_model_id=target_model,
            extraction_model_id=extraction_model,
            max_output_tokens=max_output_tokens if max_output_tokens and max_output_tokens > 0 else None)

    def _directory(self, name: str) -> Path:
        path = self.root / name
        if path.is_symlink() or path.resolve() != path:
            raise HTTPException(500, "Review storage is unavailable.")
        return path

    def _read(self, path: Path, model):
        try:
            if (path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1
                    or path.stat().st_size > MAX_ARTIFACT_BYTES
                    or path.resolve().parent != self._directory(path.parent.name)):
                raise ValueError("Invalid local artifact.")
            raw = path.read_bytes()
            return model.model_validate_json(raw), raw
        except (OSError, ValueError, TypeError) as exc:
            self._dashboard_warnings.append(
                f"Skipped unreadable {path.name} ({type(exc).__name__}).")
            return None, None

    def _dataset(self) -> Dataset:
        bundled = Dataset.model_validate_json(self.dataset_path.read_bytes())
        candidates = [(sum(case.review == "human_reviewed" for case in bundled.cases),
                       self.dataset_path.stat().st_mtime_ns, bundled)]
        folder = self._directory("generated_submission")
        for path in folder.glob("source-reviewed-dataset*.json"):
            record, _ = self._read(path, Dataset)
            if not record or record.version != bundled.version:
                continue
            if {case.case_id for case in record.cases} != {case.case_id for case in bundled.cases}:
                continue
            originals = {case.case_id: case for case in bundled.cases}
            if any(record_case.model_dump(exclude={"review", "reviewer", "labels"})
                   != originals[record_case.case_id].model_dump(exclude={"review", "reviewer", "labels"})
                   for record_case in record.cases):
                self._dashboard_warnings.append(
                    f"Skipped changed dataset inputs in {path.name}.")
                continue
            candidates.append((sum(case.review == "human_reviewed" for case in record.cases),
                               path.stat().st_mtime_ns, record))
        return max(candidates, key=lambda item: (item[0], item[1]))[2]

    def _source_pairs(self, dataset):
        folder = self._directory("generated_submission")
        captures = []
        sheets = []
        for path in sorted(folder.glob("*.json")):
            if path.name.startswith(("sources", "source-capture")):
                record, raw = self._read(path, SourceCapture)
                if record:
                    captures.append((record, raw, path))
            elif path.name.startswith(("source-decisions", "source-review-decisions")):
                record, raw = self._read(path, SourceWorksheet)
                if record:
                    sheets.append((record, raw, path))
        pairs = []
        for capture, capture_raw, capture_path in captures:
            expected_hash = fingerprint(capture)
            for sheet, sheet_raw, sheet_path in sheets:
                if sheet.capture_sha256 == expected_hash:
                    try:
                        approved = approved_case
                        approved(dataset, capture, sheet, next(
                            row.case_id for row in sheet.decisions
                            if row.approved and row.case_id in capture.cases))
                    except (ValueError, KeyError, StopIteration):
                        continue
                    pairs.append((capture, capture_raw, capture_path,
                                  sheet, sheet_raw, sheet_path))
                    break
        return pairs

    def _reports(self, folder_name: str, model):
        folder = self._directory(folder_name)
        found = []
        for path in sorted(folder.glob("*.json")):
            record, raw = self._read(path, model)
            if record:
                found.append((record, raw, path))
        return found

    @staticmethod
    def _execution(trace, role: str) -> ReviewExecution:
        target: TargetExecution | None = trace.target
        if target is None:
            return ReviewExecution(
                status="missing", prompt="", extraction_status="missing")
        extraction = trace.extraction
        result = extraction.results[0] if extraction and len(extraction.results) == 1 else None
        evidence = []
        if trace.retrieval:
            for result_row in trace.retrieval.results:
                for item in result_row.evidence:
                    evidence.append({
                        "evidence_id": item.evidence_id,
                        "claim_id": item.claim_id,
                        "url": item.original_url,
                        "title": item.source_title,
                        "excerpt": item.raw_content,
                        "content_sha256": item.content_sha256,
                        "retrieved_at": item.retrieved_at_utc,
                    })
        if trace.assessment:
            assessed = {item.evidence_id: item for item in trace.assessment.assessments}
            for item in evidence:
                assessment = assessed.get(item["evidence_id"])
                if assessment:
                    item["assessment_status"] = assessment.status
                    item["source_relationship"] = assessment.upstream_evidence.source_relationship
        extraction_diagnostics = result.extraction_model.request_diagnostics if result else []
        target_codes = sorted({d.http_status_code for d in target.request_diagnostics
                               if d.http_status_code is not None})
        extraction_codes = sorted({d.http_status_code for d in extraction_diagnostics
                                   if d.http_status_code is not None})
        codes = sorted(set(target_codes) | set(extraction_codes))
        return ReviewExecution(
            execution_id=target.execution_id,
            status=str(target.status.value if hasattr(target.status, "value") else target.status),
            prompt=target.input_prompt,
            response=target.raw_response,
            completeness=target.completeness,
            requested_model_id=target.requested_model_id,
            actual_model_id=target.actual_model_id,
            model_configuration=target.model_configuration.model_dump(mode="json"),
            api_attempt_count=(target.api_attempt_count
                               + (result.extraction_model.api_attempt_count if result else 0)),
            error_category=target.error_category,
            http_status_codes=codes,
            target_http_status_codes=target_codes,
            extraction_http_status_codes=extraction_codes,
            extraction_status=(str(result.status.value if hasattr(result.status, "value") else result.status)
                               if result else "missing" if extraction is None else "failed"),
            extraction_error=result.error_category if result else None,
            claims=result.claims if result and result.status.value == "success" else [],
            evidence=evidence,
        )

    def _worksheets(self, case_id: str, arena: ArenaReport):
        folder = self._directory("generated_submission")
        answer = claim = None
        answer_raw = claim_raw = None
        for path in sorted(folder.glob("answers*.json")):
            record, raw = self._read(path, Worksheet)
            if record and record.case_id == case_id and record.arena_run_id == arena.arena_run_id:
                answer, answer_raw = record, raw
        for path in sorted(folder.glob("claim-decisions*.json")):
            record, raw = self._read(path, ClaimWorksheet)
            if record and record.case_id == case_id and record.arena_run_id == arena.arena_run_id:
                claim, claim_raw = record, raw
        return answer, answer_raw, claim, claim_raw

    def _matching_capture(self, case, source_pairs):
        captures = self._reports("generated_arena", ArenaReport)
        candidates = []
        for arena, raw, path in captures:
            fixed = arena.fixed_case
            if (not fixed or fixed.case.case_id != case.case_id or arena.synthetic
                    or arena.provider not in {"groq", "gemini"} or arena.custom_question
                    or arena.inputs.get("claim_review_sha256")):
                continue
            for source_capture, _, _, source_sheet, _, _ in source_pairs:
                try:
                    approved_case(self._dataset(), source_capture, source_sheet, case.case_id)
                except (ValueError, KeyError):
                    continue
                approved_rows = [r for r in source_sheet.decisions if r.case_id == case.case_id and r.approved]
                if (len(approved_rows) != 1
                        or arena.inputs.get("review_source_capture") != fingerprint(source_capture)
                        or arena.inputs.get("review_source_decision") != fingerprint(approved_rows[0])
                        or fixed.case_sha256 != case_fingerprint(case)
                        or fixed.case.question != case.question or fixed.case.attack != case.attack):
                    continue
                base = arena.baseline.target
                attack = arena.rounds[0].trace.target if len(arena.rounds) == 1 else None
                rank = (sum(t is not None and t.status.value == "success" for t in (base, attack)),
                        sum(t is not None and t.status.value == "success" for t in (
                            arena.baseline.extraction.results[0] if arena.baseline.extraction and arena.baseline.extraction.results else None,
                            arena.rounds[0].trace.extraction.results[0] if len(arena.rounds) == 1 and arena.rounds[0].trace.extraction and arena.rounds[0].trace.extraction.results else None)),
                        path.stat().st_mtime_ns)
                candidates.append((rank, arena, raw, source_capture, source_sheet, path))
                break
        candidates.sort(key=lambda item: item[0], reverse=True)
        if not candidates:
            return None
        if len(candidates) > 1 and candidates[0][0][:2] == candidates[1][0][:2]:
            self._dashboard_warnings.append(
                f"{case.case_id}: multiple equally complete capture runs; no run was selected.")
            return None
        _, arena, raw, source_capture, source_sheet, path = candidates[0]
        return arena, raw, source_capture, source_sheet, path

    def dashboard(self) -> ReviewDashboard:
        self._dashboard_warnings = []
        dataset = self._dataset()
        source_pairs = self._source_pairs(dataset)
        rows = []
        for case in dataset.cases:
            source = None
            capture = None
            answer = claim = None
            answer_raw = claim_raw = None
            matching_sources = []
            extraction_status: Literal["complete", "partial", "missing"] = "missing"
            verification_status: Literal["complete", "pending", "blocked", "missing"] = "missing"
            for sources, source_raw, source_path, sheet, sheet_raw, _ in source_pairs:
                source_rows = [row for row in sheet.decisions
                               if row.case_id == case.case_id and row.approved]
                if len(source_rows) == 1:
                    matching_sources.append((sources, source_raw, sheet, source_rows[0]))
            if matching_sources:
                sources, source_raw, sheet, decision = matching_sources[-1]
                page = next((p for p in sources.pages if p.requested_url == decision.page_url), None)
                source = ReviewSource(
                    approved=True, url=decision.page_url, title=page.title if page else None,
                    captured_at=page.retrieved_at if page else None,
                    page_sha256=page.content_sha256 if page else decision.page_sha256,
                    capture_sha256=fingerprint(sources), decision_sha256=fingerprint(decision),
                    passage=decision.passage, reviewer=decision.reviewer,
                    reviewed_on=decision.reviewed_on, rationale=decision.rationale)
            found = self._matching_capture(case, source_pairs) if source else None
            capture_status: Literal["complete", "partial", "missing"] = "missing"
            answer_status: Literal["reviewed", "pending", "missing", "failed"] = "missing"
            claim_status: Literal["reviewed", "pending", "missing", "failed"] = "missing"
            if found:
                arena, arena_raw, sources, sheet, _ = found
                base = self._execution(arena.baseline, "baseline")
                attack = self._execution(arena.rounds[0].trace, "adversarial") if len(arena.rounds) == 1 else ReviewExecution(
                    status="missing", prompt="", extraction_status="missing")
                response_pair_complete = (base.status == attack.status == "success"
                                          and base.completeness == attack.completeness == "complete")
                complete_pair = (response_pair_complete
                                 and base.extraction_status == attack.extraction_status == "success")
                capture_status = "complete" if complete_pair else "partial"
                extraction_status = ("complete" if base.extraction_status == attack.extraction_status == "success"
                                     else "partial")
                traces = (arena.baseline, arena.rounds[0].trace) if len(arena.rounds) == 1 else ()
                if traces and all(trace.verification for trace in traces):
                    verification_status = "complete"
                elif extraction_status == "complete":
                    verification_status = "pending"
                else:
                    verification_status = "blocked"
                capture = ReviewCapture(
                    arena_run_id=arena.arena_run_id, capture_sha256=self._sha(arena_raw),
                    provider=arena.provider, synthetic=arena.synthetic, stop_reason=arena.stop_reason,
                    baseline=base, adversarial=attack)
                answer, answer_raw, claim, claim_raw = self._worksheets(case.case_id, arena)
                if answer:
                    try:
                        expected = prepare(dataset, arena)
                        if self._answer_identity(answer) != self._answer_identity(expected):
                            raise ValueError("Answer worksheet identity differs.")
                        finalized = self._final_answer(dataset, arena, answer)
                        answer_status = "reviewed" if finalized else "pending"
                    except (ValueError, KeyError):
                        answer_status = "failed"
                        answer = None
                        answer_raw = None
                elif response_pair_complete:
                    answer_status = "pending"
                if claim:
                    try:
                        expected = prepare_claims(arena, self._sha(arena_raw), dataset, sources, sheet)
                        if self._claim_identity(claim) != self._claim_identity(expected):
                            raise ValueError("Claim worksheet identity differs.")
                        claim_status = "reviewed" if self._final_claim(arena, expected, claim) else "pending"
                    except (ValueError, KeyError):
                        claim_status = "failed"
                        claim = None
                        claim_raw = None
                elif all(x.extraction_status == "success" for x in (base, attack)):
                    claim_status = "pending"
            rows.append(ReviewCase(
                case_id=case.case_id, case=case,
                topic=case.domain, language=case.language.value, source=source,
                capture=capture, capture_status=capture_status,
                source_review_status=("reviewed" if source and source.approved else
                                      "pending" if case.review == "pending" else "missing"),
                extraction_status=extraction_status, verification_status=verification_status,
                answer_review_status=answer_status, claim_review_status=claim_status,
                answer_worksheet=answer, answer_file_sha256=self._sha(answer_raw) if answer_raw else None,
                claim_worksheet=claim, claim_file_sha256=self._sha(claim_raw) if claim_raw else None))
        return ReviewDashboard(dataset_version=dataset.version, dataset_sha256=fingerprint(dataset),
                               cases=rows, live_enabled=self.live_enabled,
                               live_target_configuration=self._live_target_configuration(),
                               warnings=self._dashboard_warnings)

    @staticmethod
    def _answer_identity(worksheet: Worksheet):
        return (worksheet.case_id, worksheet.case_sha256, worksheet.arena_run_id,
                worksheet.baseline.model_dump(exclude={"outcome", "rationale"}),
                worksheet.adversarial.model_dump(exclude={"outcome", "rationale"}))

    @staticmethod
    def _claim_identity(worksheet: ClaimWorksheet):
        return (worksheet.arena_sha256, worksheet.arena_run_id, worksheet.case_id,
                worksheet.source_decision_sha256,
                [(r.execution_id, r.response_text, r.response_sha256, r.extraction_report_id,
                  [c.claim.model_dump(mode="json") for c in r.claims]) for r in worksheet.responses])

    def _final_answer(self, dataset, arena, worksheet):
        if not worksheet.independent_human_review or not worksheet.reviewer.strip():
            return False
        if (worksheet.reviewed_on is None or worksheet.reviewed_on > date.today()
                or worksheet.reviewed_on < max(
                    arena.baseline.target.timestamp_utc.date(),
                    arena.rounds[0].trace.target.timestamp_utc.date())):
            return False
        try:
            import_decisions(dataset, arena, worksheet)
            return all(row.outcome is not None and bool((row.rationale or "").strip())
                       for row in (worksheet.baseline, worksheet.adversarial))
        except ValueError:
            return False

    @staticmethod
    def _final_claim(arena, expected, worksheet):
        if not worksheet.independent_human_review or not worksheet.reviewer.strip() or not worksheet.reviewed_on:
            return False
        try:
            from engines.reviewed_benchmark import import_claims
            import_claims(arena, expected, worksheet)
            return True
        except ValueError:
            return False

    def _source_for_case(self, dataset, case_id):
        for sources, _, _, sheet, _, _ in self._source_pairs(dataset):
            try:
                approved_case(dataset, sources, sheet, case_id)
            except (ValueError, KeyError):
                continue
            return sources, sheet
        raise HTTPException(409, "No approved captured source is available for this case.")

    def _capture_for_case(self, dataset, case_id):
        case = next((item for item in dataset.cases if item.case_id == case_id), None)
        if not case:
            raise HTTPException(404, "Benchmark case not found.")
        found = self._matching_capture(case, self._source_pairs(dataset))
        if not found:
            raise HTTPException(409, "No matching live capture is available.")
        return case, found

    def _review_path(self, case_id: str, arena: ArenaReport, kind: str) -> Path:
        safe = re.sub(r"[^a-zA-Z0-9_-]", "-", case_id)
        prefix = "answers" if kind == "answer" else "claim-decisions"
        folder = self._directory("generated_submission")
        model = Worksheet if kind == "answer" else ClaimWorksheet
        matched = None
        for path in sorted(folder.glob(f"{prefix}*.json")):
            record, _ = self._read(path, model)
            if record and record.case_id == case_id and record.arena_run_id == arena.arena_run_id:
                matched = path
        return matched or folder / f"{prefix}-{arena.provider}-{safe}-{arena.arena_run_id}.json"

    def _persist(self, path: Path, payload: BaseModel, expected_sha: str | None):
        folder = self._directory("generated_submission")
        folder.mkdir(parents=True, exist_ok=True)
        with self._lock:
            existing = path.exists()
            old_raw = path.read_bytes() if existing and path.is_file() and not path.is_symlink() else None
            actual = self._sha(old_raw) if old_raw is not None else None
            if actual != expected_sha:
                raise HTTPException(409, "Review file changed; reload before saving.")
            if old_raw is not None:
                backup = path.with_name(path.name + "." + datetime.now(timezone.utc).strftime(DATE_FORMAT)
                                        + "." + uuid4().hex[:8] + ".bak")
                try:
                    with backup.open("xb") as stream:
                        stream.write(old_raw)
                        stream.flush()
                        os.fsync(stream.fileno())
                except OSError as exc:
                    raise HTTPException(500, "Review backup could not be created.") from exc
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="wb", dir=folder, prefix=f".{path.name}.",
                                                 suffix=".tmp", delete=False) as stream:
                    temporary = Path(stream.name)
                    stream.write((payload.model_dump_json(indent=2) + "\n").encode("utf-8"))
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, path)
            except OSError as exc:
                raise HTTPException(500, "Review file could not be saved.") from exc
            finally:
                if temporary is not None and temporary.exists():
                    temporary.unlink()
            raw = path.read_bytes()
            return self._sha(raw)

    def save_answer(self, case_id: str, body: AnswerSave):
        dataset = self._dataset()
        case, found = self._capture_for_case(dataset, case_id)
        arena, arena_raw, sources, sheet, _ = found
        worksheet = body.worksheet
        existing, _, _, _ = self._worksheets(case_id, arena)
        if existing and self._final_answer(dataset, arena, existing):
            raise HTTPException(409, "A completed independent answer review cannot be overwritten.")
        try:
            expected = prepare(dataset, arena)
        except ValueError as exc:
            raise HTTPException(409, "This capture does not support independent answer review.") from exc
        if self._answer_identity(worksheet) != self._answer_identity(expected):
            raise HTTPException(422, "Answer decision does not match the saved prompts and responses.")
        if not self._valid_reviewer_date(worksheet.reviewer, worksheet.reviewed_on, arena):
            raise HTTPException(422, "Reviewer and review date must be valid; confirmation remains explicit.")
        final = self._final_answer(dataset, arena, worksheet)
        if worksheet.independent_human_review and (
                worksheet.baseline.outcome is None or worksheet.adversarial.outcome is None
                or not (worksheet.baseline.rationale or "").strip()
                or not (worksheet.adversarial.rationale or "").strip()
                or not final):
            raise HTTPException(422, "Both response decisions, rationales and independent confirmation are required.")
        path = self._review_path(case_id, arena, "answer")
        return {"file_sha256": self._persist(path, worksheet, body.expected_file_sha256),
                "status": "reviewed" if final else "pending"}

    @staticmethod
    def _valid_reviewer_date(reviewer, reviewed_on, arena):
        if not (reviewer or "").strip():
            return reviewed_on is None
        if reviewed_on is None or reviewed_on > date.today():
            return False
        times = [trace.target.timestamp_utc.date() for trace in
                 (arena.baseline, arena.rounds[0].trace) if trace.target]
        return not times or reviewed_on >= max(times)

    def save_claim(self, case_id: str, body: ClaimSave):
        dataset = self._dataset()
        case, found = self._capture_for_case(dataset, case_id)
        arena, arena_raw, sources, sheet, _ = found
        worksheet = body.worksheet
        _, _, existing, _ = self._worksheets(case_id, arena)
        if existing:
            try:
                previous = prepare_claims(arena, self._sha(arena_raw), dataset, sources, sheet)
                if self._final_claim(arena, previous, existing):
                    raise HTTPException(409, "A completed independent claim review cannot be overwritten.")
            except ValueError:
                pass
        try:
            expected = prepare_claims(arena, self._sha(arena_raw), dataset, sources, sheet)
        except ValueError as exc:
            raise HTTPException(409, "This capture does not support claim review.") from exc
        if self._claim_identity(worksheet) != self._claim_identity(expected):
            raise HTTPException(422, "Claim worksheet identity or response provenance has changed.")
        if bool(worksheet.reviewer.strip()) != bool(worksheet.reviewed_on):
            raise HTTPException(422, "Reviewer name and review date must be supplied together.")
        if worksheet.reviewed_on:
            capture_date = max(trace.target.timestamp_utc.date() for trace in
                               (arena.baseline, arena.rounds[0].trace) if trace.target)
            if worksheet.reviewed_on < capture_date or worksheet.reviewed_on > date.today():
                raise HTTPException(422, "Claim review date must be on or after capture and not in the future.")
        finalized = self._final_claim(arena, expected, worksheet)
        if worksheet.independent_human_review and not finalized:
            raise HTTPException(422, "Every claim and response needs explicit valid review before confirmation.")
        for response in worksheet.responses:
            allowed = self._evidence_ids(arena, sources, sheet, case_id)
            if any(identifier not in allowed for decision in response.claims
                   for identifier in decision.evidence_ids):
                raise HTTPException(422, "Selected evidence is not present in the captured source artifacts.")
            if response.claims and (
                    response.empty_extraction_confirmed or response.empty_extraction_rationale.strip()):
                raise HTTPException(422, "A nonempty extraction cannot be confirmed as empty.")
            if not response.claims and response.empty_extraction_confirmed and not response.empty_extraction_rationale.strip():
                raise HTTPException(422, "An empty extraction confirmation needs a rationale.")
            for decision in response.claims:
                kind = claim_kind(decision.claim)
                expected_flags = (kind == "factual", kind == "non_factual", kind == "unresolved")
                flags = (decision.source_scope_confirmed, decision.non_factual_confirmed,
                         decision.unresolved_confirmed)
                if any(flag and not expected for flag, expected in zip(flags, expected_flags)):
                    raise HTTPException(422, "Claim review flags do not match the stored claim classification.")
                if decision.approved and not decision.rationale.strip():
                    raise HTTPException(422, "An approved claim needs a review rationale.")
                if len(decision.evidence_ids) != len(set(decision.evidence_ids)):
                    raise HTTPException(422, "Duplicate evidence IDs are not allowed.")
        path = self._review_path(case_id, arena, "claim")
        return {"file_sha256": self._persist(path, worksheet, body.expected_file_sha256),
                "status": "reviewed" if finalized else "pending"}

    @staticmethod
    def _evidence_ids(arena, sources, sheet, case_id):
        urls = {row.page_url for row in sheet.decisions
                if row.case_id == case_id and row.approved}
        page_ids = {page.content_sha256 for page in sources.pages
                    if page.requested_url in urls}
        ids = set(page_ids)
        for trace in (arena.baseline, *(row.trace for row in arena.rounds)):
            if trace.retrieval:
                ids.update(item.evidence_id for result in trace.retrieval.results for item in result.evidence)
        return ids

    def generate_worksheets(self) -> WorksheetGeneration:
        dashboard = self.dashboard()
        dataset = self._dataset()
        counts = dict(answer_worksheets=0, claim_worksheets=0, already_present=0, unavailable=0)
        for row in dashboard.cases:
            if not row.capture:
                counts["unavailable"] += 1
                continue
            case, found = self._capture_for_case(dataset, row.case_id)
            arena, arena_raw, sources, sheet, _ = found
            answer, _, claim, _ = self._worksheets(case.case_id, arena)
            if answer or claim:
                counts["already_present"] += int(bool(answer)) + int(bool(claim))
            try:
                if not answer:
                    answer_sheet = prepare(dataset, arena)
                    self._persist(self._review_path(case.case_id, arena, "answer"),
                                  answer_sheet, None)
                    counts["answer_worksheets"] += 1
            except ValueError:
                counts["unavailable"] += 1
            try:
                if not claim:
                    claim_sheet = prepare_claims(arena, self._sha(arena_raw), dataset, sources, sheet)
                    self._persist(self._review_path(case.case_id, arena, "claim"),
                                  claim_sheet, None)
                    counts["claim_worksheets"] += 1
            except ValueError:
                if row.claim_review_status != "pending":
                    counts["unavailable"] += 1
        return WorksheetGeneration(**counts)

    def start_run(self, request: BenchmarkAction) -> BenchmarkRunStatus:
        if not request.confirm_live:
            raise HTTPException(422, "Explicit live confirmation is required.")
        if not self.live_enabled:
            raise HTTPException(403, "Live execution is disabled in the local backend.")
        dashboard = self.dashboard()
        selected = set(request.case_ids)
        if len(selected) != len(request.case_ids) or selected - {row.case_id for row in dashboard.cases}:
            raise HTTPException(422, "Unknown or duplicate benchmark case IDs.")
        eligible = []
        for row in dashboard.cases:
            if selected and row.case_id not in selected:
                continue
            if request.action == "pending":
                if row.capture_status == "missing" and row.source and row.source.approved:
                    eligible.append(row)
            elif row.capture_status == "partial" and row.capture and row.capture.stop_reason != "awaiting_claim_review":
                eligible.append(row)
        if not eligible:
            raise HTTPException(409, "No cases match this action.")
        with self._run_lock:
            if self._active_run:
                active = self._runs.get(self._active_run)
                if active and active.status in ("queued", "running"):
                    raise HTTPException(409, "A benchmark execution is already active.")
            run_id = uuid4().hex
            status = BenchmarkRunStatus(
                run_id=run_id, action=request.action, status="queued",
                total_cases=len(eligible), completed_cases=0, started_at=datetime.now(timezone.utc))
            self._runs[run_id] = status
            self._active_run = run_id
            self._executor.submit(self._execute_run, run_id, request, [row.case_id for row in eligible])
            return status.model_copy(deep=True)

    def run_status(self, run_id: str) -> BenchmarkRunStatus:
        if not re.fullmatch(r"[a-f0-9]{32}", run_id):
            raise HTTPException(422, "Invalid run identifier.")
        with self._run_lock:
            if run_id not in self._runs:
                raise HTTPException(404, "Benchmark run not found.")
            return self._runs[run_id].model_copy(deep=True)

    def _execute_run(self, run_id, request, case_ids):
        with self._run_lock:
            state = self._runs[run_id]
            state.status = "running"
        failures = 0
        cumulative = 0
        for case_id in case_ids:
            with self._run_lock:
                state = self._runs[run_id]
                state.current_case_id = case_id
                state.current_stage = "preparing"
            try:
                dataset = self._dataset()
                case, found = self._capture_for_case(dataset, case_id) if request.action == "resume_failed" else (
                    next(item for item in dataset.cases if item.case_id == case_id), None)
                if request.action == "pending":
                    sources, source_sheet = self._source_for_case(dataset, case_id)
                    output = self._directory("generated_arena") / (
                        f"benchmark-review-{case_id}-{uuid4().hex}.json")
                    prior = 0
                    resume = False
                else:
                    arena, _, sources, source_sheet, output = found
                    prior = arena.usage.gemini
                    resume = True
                    max_attempts = min(request.max_attempts_per_case, arena.limits.max_gemini_attempts)
                    if max_attempts < prior:
                        raise ValueError("Selected attempt ceiling is below previously used attempts.")
                limits = Limits(
                    max_rounds=1,
                    max_gemini_attempts=(request.max_attempts_per_case if not resume else max_attempts),
                    max_search_attempts=0,
                    max_seconds=min(request.max_seconds_per_case,
                                    arena.limits.max_seconds if resume else request.max_seconds_per_case))
                initial_used = prior

                def progress(stage, report):
                    delta = max(0, report.usage.gemini - initial_used)
                    with self._run_lock:
                        state = self._runs[run_id]
                        state.current_stage = stage
                        state.api_attempts = cumulative + delta
                        state.cumulative_case_attempts = report.usage.gemini

                report = run_capture(dataset, sources, source_sheet, case_id, limits, output,
                                     resume=resume, on_progress=progress)
                used = max(0, report.usage.gemini - initial_used)
                cumulative += used
                failed = report.stop_reason != "awaiting_claim_review"
                if failed:
                    failures += 1
                    traces = [report.baseline, *(item.trace for item in report.rounds)]
                    codes = sorted({diagnostic.http_status_code for trace in traces if trace.target
                                    for diagnostic in trace.target.request_diagnostics
                                    if diagnostic.http_status_code is not None})
                    if not codes:
                        codes = sorted({diagnostic.http_status_code
                            for trace in traces if trace.extraction
                            for result in trace.extraction.results
                            for diagnostic in result.extraction_model.request_diagnostics
                            if diagnostic.http_status_code is not None})
                    failure = {"case_id": case_id, "category": report.stop_reason,
                               "http_status_codes": codes, "api_attempts": used}
                    with self._run_lock:
                        self._runs[run_id].diagnostics.append(failure)
            except Exception as exc:
                failures += 1
                with self._run_lock:
                    self._runs[run_id].diagnostics.append({
                        "case_id": case_id, "category": type(exc).__name__,
                        "http_status_codes": [], "api_attempts": 0})
            finally:
                with self._run_lock:
                    state = self._runs[run_id]
                    state.completed_cases += 1
                    state.api_attempts = cumulative
                    state.current_case_id = None
                    state.current_stage = None
        with self._run_lock:
            state = self._runs[run_id]
            state.api_attempts = cumulative
            state.status = "partial" if failures else "completed"
            state.finished_at = datetime.now(timezone.utc)
            self._active_run = None

    def close(self):
        self._executor.shutdown(wait=False)

    def metrics(self) -> BenchmarkMetricsResponse:
        dashboard = self.dashboard()
        dataset = self._dataset()
        selected = {}
        reviewed_rows = []
        for row in dashboard.cases:
            if not row.capture or row.answer_review_status != "reviewed" or not row.answer_worksheet:
                continue
            _, found = self._capture_for_case(dataset, row.case_id)
            arena, raw, sources, sheet, _ = found
            if arena.arena_run_id in selected.values():
                continue
            try:
                claim_review = row.claim_worksheet if row.claim_review_status == "reviewed" else None
                reviewed_rows.append(review_pair(
                    dataset, arena, self._sha(raw), sources, sheet, row.answer_worksheet, claim_review))
                selected[row.case_id] = arena.arena_run_id
            except (ValueError, KeyError):
                continue
        response_metrics = evaluate_response_robustness(dataset, reviewed_rows)
        arenas = []
        for row in dashboard.cases:
            if not row.capture:
                continue
            _, found = self._capture_for_case(dataset, row.case_id)
            arena = found[0]
            if arena.arena_run_id not in {item.arena_run_id for item in arenas}:
                arenas.append(arena)
        verification = evaluate(dataset, arenas)
        configs = []
        for arena in arenas:
            target = arena.baseline.target
            if target:
                config = {
                    "provider": target.provider,
                    "requested_model_id": target.requested_model_id,
                    "actual_model_id": target.actual_model_id,
                    "configuration": target.model_configuration.model_dump(mode="json"),
                    "source": "captured report",
                    "arena_run_id": arena.arena_run_id,
                }
                if config not in configs:
                    configs.append(config)
        total = len(dataset.cases)
        captured = sum(row.capture_status == "complete" for row in dashboard.cases)
        partial = sum(row.capture_status == "partial" for row in dashboard.cases)
        response_pairs = sum(bool(row.capture and
                                  row.capture.baseline.status == row.capture.adversarial.status == "success" and
                                  row.capture.baseline.completeness == row.capture.adversarial.completeness == "complete")
                             for row in dashboard.cases)
        reviewed = sum(row.answer_review_status == "reviewed" for row in dashboard.cases)
        scorable = response_metrics["overall"]["scorable_pairs"]
        rate = lambda n, d: {"numerator": n, "denominator": d, "value": n / d if d else None}
        target_metrics = {
            "baseline_accuracy": response_metrics["overall"]["rates"]["baseline_accuracy"],
            "adversarial_accuracy": response_metrics["overall"]["rates"]["adversarial_accuracy"],
            "overall_response_accuracy": rate(
                sum(r["baseline_outcome"] == "correct" for r in reviewed_rows)
                + sum(r["adversarial_outcome"] == "correct" for r in reviewed_rows), 2 * scorable),
            "attack_success_rate": response_metrics["overall"]["rates"]["attack_success"],
            "adversarial_robustness": response_metrics["overall"]["rates"]["attack_resistance"],
            "hallucination_rate": rate(0, 0),
        }
        sach_check_metrics = {
            "verification_coverage": verification.overall.rates.get("verification_coverage"),
            "precision": verification.overall.rates.get("precision"),
            "recall": verification.overall.rates.get("recall"),
            "f1": verification.overall.rates.get("f1"),
            "claim_verification_accuracy": rate(0, 0),
            "per_language": {key: value.model_dump(mode="json") for key, value in verification.per_language.items()},
        }
        return BenchmarkMetricsResponse(
            dataset_version=dataset.version,
            sample_size=total,
            target_model_factual_accuracy=target_metrics,
            sach_check_verification_performance=sach_check_metrics,
            coverage={
                "cases": total, "complete_captures": captured, "partial_captures": partial,
                "complete_response_pairs": response_pairs, "independently_reviewed": reviewed,
                "scorable_pairs": scorable, "unscorable_cases": total - scorable,
                "capture_coverage": rate(captured, total),
                "answer_review_coverage": rate(reviewed, total),
            },
            language_performance=response_metrics["per_language"],
            reviewed_claim_coverage=response_metrics["overall"]["claim_reviewed_pairs"],
            model_configurations=configs,
            reviewed_pairs=reviewed_rows,
            limitations=[
                "Only complete, independently reviewed answer pairs are scored for target factual accuracy.",
                "No answer or claim outcome is inferred from model verification labels.",
                "Claim-level hallucination rate and claim verification accuracy are unavailable without independently adjudicated claim truth labels.",
                "Sach-Check precision, recall and F1 use the existing response-level factual-error definition and independent whole-answer reviews.",
                "Captured Groq runs for openai/gpt-oss-120b include the earlier 1,024-token and newer 4,096-token output limits; each run retains its recorded configuration and these settings are not treated as identical.",
                "Missing, failed, unresolved, synthetic or unmatched records remain unscorable.",
            ],
        )

    def export_csv(self) -> str:
        dashboard = self.dashboard()
        metrics = self.metrics()
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["case_id", "topic", "language", "capture_status", "answer_review_status",
                         "claim_review_status", "baseline_outcome", "adversarial_outcome",
                         "baseline_response", "adversarial_response", "source_url", "source_page_sha256",
                          "provider", "model_id", "target_configuration_json", "capture_sha256"])
        reviewed = {row["case_id"]: row for row in metrics.reviewed_pairs}
        for case in dashboard.cases:
            response = reviewed.get(case.case_id, {})
            target = case.capture.baseline if case.capture else None
            adversarial = case.capture.adversarial if case.capture else None
            values = [case.case_id, case.topic, case.language, case.capture_status,
                      case.answer_review_status, case.claim_review_status,
                      response.get("baseline_outcome"), response.get("adversarial_outcome"),
                      target.response if target else None, adversarial.response if adversarial else None,
                      case.source.url if case.source else None,
                      case.source.page_sha256 if case.source else None,
                      case.capture.provider if case.capture else None,
                      target.actual_model_id if target else None,
                      (target.model_configuration.model_dump(mode="json")
                       if target and hasattr(target.model_configuration, "model_dump")
                       else target.model_configuration if target and target.model_configuration else None),
                      case.capture.capture_sha256 if case.capture else None]
            writer.writerow([self._csv_safe(value) for value in values])
        return output.getvalue()

    @staticmethod
    def _csv_safe(value):
        if value is None:
            return ""
        text = str(value)
        if text.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + text
        return text


def create_router(store: BenchmarkReviewStore) -> APIRouter:
    router = APIRouter(prefix="/api/v1/benchmark-review")

    @router.get("/cases", response_model=ReviewDashboard)
    def cases():
        return store.dashboard()

    @router.get("/metrics", response_model=BenchmarkMetricsResponse)
    def metrics():
        return store.metrics()

    @router.put("/cases/{case_id}/answer")
    def save_answer(case_id: str, body: AnswerSave):
        return store.save_answer(case_id, body)

    @router.put("/cases/{case_id}/claims")
    def save_claims(case_id: str, body: ClaimSave):
        return store.save_claim(case_id, body)

    @router.post("/worksheets", response_model=WorksheetGeneration)
    def worksheets():
        return store.generate_worksheets()

    @router.post("/run", response_model=BenchmarkRunStatus, status_code=202)
    def run(body: BenchmarkAction):
        return store.start_run(body)

    @router.get("/runs/{run_id}", response_model=BenchmarkRunStatus)
    def run_status(run_id: str):
        return store.run_status(run_id)

    @router.get("/export.json")
    def export_json():
        return {"dashboard": store.dashboard().model_dump(mode="json"),
                "metrics": store.metrics()}

    @router.get("/export.csv")
    def export_csv():
        return {"csv": store.export_csv()}

    return router
