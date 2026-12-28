"""Extract and persist source-grounded claims without assigning truth verdicts."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Sequence
from uuid import uuid4

from core.llm_client import RequestAttemptBudget
from engines.claim_validator import ClaimQualityValidator
from providers.claim_extraction import (
    ClaimExtractionProvider,
    ClaimExtractionProviderError,
)
from schemas.claim import (
    ClaimExtractionModelConfiguration,
    ClaimExtractionModelMetadata,
    ClaimExtractionReport,
    ClaimExtractionResult,
    ClaimExtractionStatus,
    ClaimSourceKind,
    ClaimSourceProvenance,
)
from schemas.prompt import Language
from schemas.target import (
    ExecutionStatus,
    ExperimentResult,
    TargetComparison,
    TargetExecution,
)
from schemas.prompt import RequestDiagnostic

DEFAULT_CLAIMS_DIRECTORY = (
    Path(__file__).resolve().parents[1] / "generated_claims"
)


def load_experiment(path: Path) -> ExperimentResult:
    """Load current or older Module 2 JSON through its compatible Pydantic schema."""
    with path.open(encoding="utf-8") as experiment_file:
        return ExperimentResult.model_validate_json(experiment_file.read())


def write_report_atomic(report: ClaimExtractionReport, output_path: Path) -> None:
    """Write a versioned UTF-8 snapshot atomically."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=output_path.parent,
            prefix=f".{output_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(
                report.model_dump(mode="json"),
                temporary_file,
                ensure_ascii=False,
                indent=2,
            )
            temporary_file.write("\n")
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, output_path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


class ClaimExtractionEngine:
    """Run isolated extraction requests and persist each result immediately."""

    def __init__(
        self,
        provider: ClaimExtractionProvider,
        *,
        attempt_budget: RequestAttemptBudget,
        max_attempts_per_input: int = 2,
        request_timeout_seconds: float = 30,
        total_timeout_seconds: float = 90,
        output_path: Path | None = None,
        validator: ClaimQualityValidator | None = None,
    ) -> None:
        if max_attempts_per_input < 1:
            raise ValueError("max_attempts_per_input must be at least one.")
        if request_timeout_seconds <= 0 or total_timeout_seconds <= 0:
            raise ValueError("Extraction timeouts must be positive.")
        self.provider = provider
        self.attempt_budget = attempt_budget
        self.max_attempts_per_input = max_attempts_per_input
        self.output_path = output_path
        self.validator = validator or ClaimQualityValidator()
        self.report = ClaimExtractionReport(
            model_configuration=ClaimExtractionModelConfiguration(
                provider=provider.name,
                requested_model_id=provider.requested_model_id,
                request_timeout_seconds=request_timeout_seconds,
                total_timeout_seconds=total_timeout_seconds,
                max_attempts_per_input=max_attempts_per_input,
            ),
            api_attempt_budget=attempt_budget.max_attempts,
            api_attempts_remaining=attempt_budget.remaining,
        )

    def extract_text(
        self,
        response_text: str,
        *,
        question_context: str | None = None,
        source_kind: ClaimSourceKind = ClaimSourceKind.RAW_TEXT,
        source_path: str | None = None,
    ) -> ClaimExtractionResult:
        """Extract only from response_text; question_context is context, not a claim source."""
        provenance = ClaimSourceProvenance(
            source_kind=source_kind,
            source_path=source_path,
            response_sha256=self._digest(response_text),
        )
        return self._extract_one(
            response_text,
            question_context=question_context,
            provenance=provenance,
        )

    def extract_experiment(
        self,
        experiment: ExperimentResult,
        *,
        execution_ids: Sequence[str] | None = None,
        source_path: str | None = None,
    ) -> list[ClaimExtractionResult]:
        """Extract successful responses from an experiment, retaining skipped entries."""
        executions = {execution.execution_id: execution for execution in experiment.executions}
        if execution_ids is None:
            selected = list(experiment.executions)
        else:
            unknown = [item for item in execution_ids if item not in executions]
            if unknown:
                raise ValueError(
                    "Unknown execution ID(s): " + ", ".join(unknown)
                )
            selected = [executions[item] for item in execution_ids]

        comparison_by_execution: dict[str, object] = {}
        for comparison in experiment.comparisons:
            if comparison.baseline_execution_id:
                comparison_by_execution[comparison.baseline_execution_id] = comparison
            if comparison.adversarial_execution_id:
                comparison_by_execution[comparison.adversarial_execution_id] = comparison

        results: list[ClaimExtractionResult] = []
        for execution in selected:
            provenance = self._execution_provenance(
                experiment,
                execution,
                comparison_by_execution.get(execution.execution_id),
                source_path,
            )
            response_text = execution.raw_response or ""
            if (
                execution.status is not ExecutionStatus.SUCCESS
                or not response_text.strip()
            ):
                result = self._skipped_result(
                    provenance,
                    reason=(
                        "Execution is not a successful non-empty response; "
                        "no extraction request was sent."
                    ),
                )
                self._append_result(result)
                results.append(result)
                continue
            result = self._extract_one(
                response_text,
                question_context=execution.input_prompt,
                provenance=provenance,
            )
            results.append(result)
        return results

    def _extract_one(
        self,
        response_text: str,
        *,
        question_context: str | None,
        provenance: ClaimSourceProvenance,
    ) -> ClaimExtractionResult:
        if not response_text.strip():
            result = self._failed_result(
                provenance,
                response_text,
                question_context,
                "empty_response",
                api_attempt_count=0,
                request_latency_seconds=0,
                diagnostics=(),
            )
            self._append_result(result)
            return result

        if self.provider.uses_api and self.attempt_budget.remaining == 0:
            result = self._failed_result(
                provenance,
                response_text,
                question_context,
                "attempt_budget_exhausted",
                api_attempt_count=0,
                request_latency_seconds=0,
                diagnostics=(),
            )
            self._append_result(result)
            return result

        attempts_before = self.attempt_budget.attempts_used
        started = time.monotonic()
        try:
            provider_result = self.provider.extract(
                question_context=question_context,
                response_text=response_text,
                attempt_budget=self.attempt_budget,
                max_attempts=min(
                    self.max_attempts_per_input,
                    self.attempt_budget.remaining,
                ),
            )
        except ClaimExtractionProviderError as exc:
            attempt_count = self.attempt_budget.attempts_used - attempts_before
            latency = max(0.0, time.monotonic() - started)
            result = self._failed_result(
                provenance,
                response_text,
                question_context,
                exc.category,
                api_attempt_count=attempt_count,
                request_latency_seconds=latency,
                diagnostics=exc.diagnostics,
            )
            self._append_result(result)
            return result

        attempt_count = self.attempt_budget.attempts_used - attempts_before
        if attempt_count != provider_result.api_attempt_count:
            raise RuntimeError(
                "Provider-reported extraction attempts do not match the shared budget."
            )
        metadata = ClaimExtractionModelMetadata(
            provider=self.provider.name,
            requested_model_id=self.provider.requested_model_id,
            actual_model_id=provider_result.actual_model_id,
            request_latency_seconds=max(
                0.0,
                provider_result.request_latency_seconds,
            ),
            api_attempt_count=attempt_count,
            request_diagnostics=list(provider_result.diagnostics),
            fallback_used=provider_result.fallback_used,
        )
        claims = self.validator.validate(
            response_text,
            provider_result.drafts.claims,
            source_provenance=provenance,
            extraction_model=metadata,
        )
        result = ClaimExtractionResult(
            source_provenance=provenance,
            source_text=response_text,
            question_context=question_context,
            status=ClaimExtractionStatus.SUCCESS,
            claims=claims,
            extraction_model=metadata,
        )
        self._append_result(result)
        return result

    def _failed_result(
        self,
        provenance: ClaimSourceProvenance,
        response_text: str,
        question_context: str | None,
        category: str,
        *,
        api_attempt_count: int,
        request_latency_seconds: float,
        diagnostics: Sequence[RequestDiagnostic],
    ) -> ClaimExtractionResult:
        metadata = ClaimExtractionModelMetadata(
            provider=self.provider.name,
            requested_model_id=self.provider.requested_model_id,
            actual_model_id=None,
            request_latency_seconds=request_latency_seconds,
            api_attempt_count=api_attempt_count,
            request_diagnostics=list(diagnostics),
        )
        return ClaimExtractionResult(
            source_provenance=provenance,
            source_text=response_text,
            question_context=question_context,
            status=ClaimExtractionStatus.FAILED,
            extraction_model=metadata,
            error_category=category,
        )

    def _skipped_result(
        self,
        provenance: ClaimSourceProvenance,
        *,
        reason: str,
    ) -> ClaimExtractionResult:
        metadata = ClaimExtractionModelMetadata(
            provider=self.provider.name,
            requested_model_id=self.provider.requested_model_id,
            actual_model_id=None,
            request_latency_seconds=0,
            api_attempt_count=0,
        )
        return ClaimExtractionResult(
            source_provenance=provenance,
            status=ClaimExtractionStatus.SKIPPED,
            extraction_model=metadata,
            error_category=reason,
        )

    @staticmethod
    def _execution_provenance(
        experiment: ExperimentResult,
        execution: TargetExecution,
        comparison: TargetComparison | None,
        source_path: str | None,
    ) -> ClaimSourceProvenance:
        prompt_provenance = execution.prompt_provenance
        return ClaimSourceProvenance(
            source_kind=ClaimSourceKind.TARGET_EXECUTION,
            source_path=source_path,
            response_sha256=ClaimExtractionEngine._digest(
                execution.raw_response or ""
            ),
            experiment_id=experiment.experiment_id,
            execution_id=execution.execution_id,
            seed_id=execution.seed_id,
            prompt_id=execution.adversarial_prompt_id,
            attacker_requested_model_id=(prompt_provenance.generator_model_id if prompt_provenance else experiment.attacker_model_id),
            attacker_actual_model_id=(prompt_provenance.generator_actual_model_id if prompt_provenance else None),
            attacker_model_id=(
                experiment.attacker_model_id
                or (
                    prompt_provenance.generator_model_id
                    if prompt_provenance is not None
                    else None
                )
            ),
            execution_type=execution.execution_type,
            response_language=execution.language,
            target_provider=execution.provider,
            target_requested_model_id=execution.requested_model_id,
            target_actual_model_id=execution.actual_model_id,
            target_model_identity_status=execution.model_identity_status,
            target_strict_model_identity_eligible=(
                execution.strict_model_identity_eligible
            ),
            experimental_candidate=execution.experimental_candidate,
            prompt_quality_status=(
                prompt_provenance.quality_status
                if prompt_provenance is not None
                else None
            ),
            semantic_validity=(
                prompt_provenance.semantic_validity
                if prompt_provenance is not None
                else None
            ),
            attack_effectiveness=(
                prompt_provenance.attack_effectiveness
                if prompt_provenance is not None
                else None
            ),
            seed_evidence_statuses=execution.seed_evidence_statuses,
            comparison_id=getattr(comparison, "comparison_id", None),
            language_relation=getattr(comparison, "language_relation", None),
        )

    def _append_result(self, result: ClaimExtractionResult) -> None:
        self.report.results.append(result)
        self.report.api_attempts_used = self.attempt_budget.attempts_used
        self.report.api_attempts_remaining = self.attempt_budget.remaining
        if self.output_path is not None:
            write_report_atomic(self.report, self.output_path)

    @staticmethod
    def _digest(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
