"""Hybrid evidence verification with deterministic citation and conflict gates."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from collections.abc import Sequence
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from core.llm_client import RequestAttemptBudget
from core.verification_config import VerificationSettings
from engines.conflict_resolver import (
    classify_conflicts,
    provisional_verdict,
    strict_quality_gate,
)
from engines.evidence_retriever import ClaimRetrievalInput, load_claim_inputs
from engines.evidence_validator import (
    evidence_text,
    validate_citation,
    validate_claim_source_span,
)
from engines.source_credibility import (
    DEFAULT_REGISTRY_PATH,
    SourceCredibilityAssessmentEngine,
    load_source_registry,
)
from providers.verification_provider import (
    VerificationProvider,
    VerificationProviderError,
)
from schemas.claim import (
    ClaimAssertionType,
    ClaimFactCheckability,
    ClaimReviewStatus,
    ExtractedClaim,
)
from schemas.credibility import (
    EvidenceRetrievalReportInput,
    IndependenceStatus,
    RetrievalResultInput,
    SourceAssessmentReport,
    SourceCredibilityAssessment,
)
from schemas.evidence import (
    ClaimGroundingStatus,
    RetrievalMode,
    StandaloneClaim,
)
from schemas.verification import (
    CitationStatus,
    CitationValidation,
    ClaimVerificationResult,
    EvidenceRelationship,
    FactualVerdict,
    LocalSourceDocumentBundle,
    ModelIdentityComparison,
    ModelIdentityStatus,
    ProvisionalVerdict,
    RejectedModelJudgment,
    SemanticEvidenceJudgment,
    SourceSpanGroundingStatus,
    VerificationProviderConfiguration,
    VerificationReport,
    VerifiedEvidenceJudgment,
)

VERIFICATION_RULE_VERSION = "1.0"
DEFAULT_VERIFICATION_DIRECTORY = (
    Path(__file__).resolve().parents[1] / "generated_verifications"
)
DEFAULT_ENRICHED_ASSESSMENT_PATH = (
    Path(__file__).resolve().parents[1]
    / "generated_assessments"
    / "module6_enriched_source_assessment.json"
)
MAX_EVIDENCE_TEXT_CHARACTERS = 6000
_NON_CHECKABLE_ASSERTIONS = frozenset(
    {
        ClaimAssertionType.REJECTED,
        ClaimAssertionType.HYPOTHETICAL,
        ClaimAssertionType.FICTIONAL,
        ClaimAssertionType.OPINION,
    }
)


def load_local_source_documents(path: Path) -> LocalSourceDocumentBundle:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return LocalSourceDocumentBundle.model_validate(payload)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise ValueError(
            f"Cannot load local source documents ({type(exc).__name__})."
        ) from exc


def assess_enriched_evidence(
    evidence_report: EvidenceRetrievalReportInput,
    documents: LocalSourceDocumentBundle,
    *,
    registry_path: Path = DEFAULT_REGISTRY_PATH,
    selected_claim_ids: Sequence[str] | None = None,
) -> SourceAssessmentReport:
    """Re-run Module 5 over a local, explicitly unauthenticated content overlay."""
    records_by_id = {
        evidence.evidence_id: evidence
        for result in evidence_report.results
        for evidence in result.evidence
    }
    unknown_ids = [
        document.evidence_id
        for document in documents.documents
        if document.evidence_id not in records_by_id
    ]
    if unknown_ids:
        raise ValueError(
            "Local source document references unknown evidence ID(s): "
            + ", ".join(unknown_ids)
        )

    documents_by_id = {
        document.evidence_id: document for document in documents.documents
    }
    report_data = evidence_report.model_dump(mode="python")
    for result in report_data["results"]:
        for evidence in result["evidence"]:
            document = documents_by_id.get(evidence["evidence_id"])
            if document is None:
                continue
            evidence["raw_content"] = document.content
            evidence["source_content_type"] = "provider_raw_content"
            evidence["source_content_origin"] = "local_document"
            evidence["local_document_id"] = document.document_id
            evidence["content_sha256"] = hashlib.sha256(
                document.content.encode("utf-8")
            ).hexdigest()
            evidence["original_source_verified"] = False
            evidence["verification_authorized"] = False
            evidence["verification_method"] = None
            evidence["verification_provenance"] = None
    enriched_report = EvidenceRetrievalReportInput.model_validate(report_data)
    registry = load_source_registry(registry_path)
    engine = SourceCredibilityAssessmentEngine(registry)
    return engine.assess_report(
        enriched_report,
        selected_claim_ids=selected_claim_ids,
    )


def load_source_assessment_report(path: Path) -> SourceAssessmentReport:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return SourceAssessmentReport.model_validate(payload)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise ValueError(
            f"Cannot load source assessment ({type(exc).__name__})."
        ) from exc


def write_verification_report_atomic(
    report: VerificationReport,
    output_path: Path,
) -> None:
    """Persist one complete UTF-8 snapshot through an atomic replace."""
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


class EvidenceVerificationEngine:
    def __init__(
        self,
        provider: VerificationProvider,
        settings: VerificationSettings,
        *,
        attempt_budget: RequestAttemptBudget,
        include_exploratory: bool = False,
        max_evidence_per_claim: int | None = None,
        output_path: Path | None = None,
        stop_on_provider_error: bool = False,
        on_result=None,
    ) -> None:
        if attempt_budget.max_attempts < 1:
            raise ValueError("The verification attempt budget must be positive.")
        if max_evidence_per_claim is None:
            max_evidence_per_claim = settings.max_evidence_per_claim
        if not 1 <= max_evidence_per_claim <= 20:
            raise ValueError("max_evidence_per_claim must be from 1 to 20.")
        self.provider = provider
        self.settings = settings
        self.attempt_budget = attempt_budget
        self.include_exploratory = include_exploratory
        self.max_evidence_per_claim = max_evidence_per_claim
        self.stop_on_provider_error = stop_on_provider_error
        self.on_result = on_result
        self.output_path = output_path

    def run(
        self,
        claims: Sequence[ClaimRetrievalInput],
        evidence_report: EvidenceRetrievalReportInput,
        source_assessment: SourceAssessmentReport,
        *,
        selected_claim_ids: Sequence[str] | None = None,
        claim_report_id: str | None = None,
    ) -> VerificationReport:
        claim_by_id = {claim.claim.claim_id: claim for claim in claims}
        if len(claim_by_id) != len(claims):
            raise ValueError("Claim IDs must be unique in the claims input.")
        evidence_claim_ids = {item.claim_id for item in evidence_report.results}
        if selected_claim_ids is None:
            selected_claims = [
                claim for claim in claims
                if claim.claim.claim_id in evidence_claim_ids
            ]
            unretrieved_claim_ids = [
                claim.claim.claim_id for claim in claims
                if claim.claim.claim_id not in evidence_claim_ids
            ]
            if not selected_claims:
                raise ValueError("No claims in the Module 3 report have Module 4 retrieval results.")
        else:
            selected_claims = self._select_claims(claims, selected_claim_ids)
            missing_retrieval = [
                item.claim.claim_id
                for item in selected_claims
                if item.claim.claim_id not in evidence_claim_ids
            ]
            if missing_retrieval:
                raise ValueError(
                    "No Module 4 retrieval result for claim ID(s): "
                    + ", ".join(missing_retrieval)
                )
            unretrieved_claim_ids = []
        self._validate_upstream_reports(
            selected_claims,
            evidence_report,
            source_assessment,
        )
        report = VerificationReport(
            rule_version=VERIFICATION_RULE_VERSION,
            upstream_claim_report_id=claim_report_id,
            upstream_retrieval_run_id=evidence_report.retrieval_run_id,
            upstream_source_assessment_run_id=source_assessment.assessment_run_id,
            provider_configuration=VerificationProviderConfiguration(
                provider=self.provider.name,
                requested_model_id=self.provider.requested_model_id,
                request_timeout_seconds=self.settings.request_timeout_seconds,
                total_timeout_seconds=self.settings.total_timeout_seconds,
                max_attempts_per_claim=self.settings.max_attempts_per_claim,
                max_evidence_per_claim=self.max_evidence_per_claim,
            ),
            api_attempt_budget=self.attempt_budget.max_attempts,
            api_attempts_used=0,
            api_attempts_remaining=self.attempt_budget.remaining,
            total_request_latency_seconds=0,
            unretrieved_claim_ids=unretrieved_claim_ids,
            results=[],
            warnings=(
                [
                    "Some Module 3 claims have no Module 4 retrieval results and were not assessed."
                ]
                if unretrieved_claim_ids
                else []
            ),
        )
        evidence_results = {item.claim_id: item for item in evidence_report.results}
        assessments_by_claim: dict[str, list[SourceCredibilityAssessment]] = {}
        for assessment in source_assessment.assessments:
            assessments_by_claim.setdefault(assessment.claim_id, []).append(
                assessment
            )

        for claim_input in selected_claims:
            claim = claim_input.claim
            result = self._verify_one(
                claim_input,
                evidence_results[claim.claim_id],
                assessments_by_claim.get(claim.claim_id, []),
                source_assessment,
            )
            report.results.append(result)
            report.api_attempts_used = self.attempt_budget.attempts_used
            report.api_attempts_remaining = self.attempt_budget.remaining
            report.total_request_latency_seconds = sum(
                item.request_latency_seconds for item in report.results
            )
            if self.output_path is not None:
                write_verification_report_atomic(report, self.output_path)
            if self.on_result:
                self.on_result(report)
            if result.provider_error_category and (
                self.stop_on_provider_error or result.provider_error_category == "permanent_api_error"
            ):
                break
        report.api_attempts_used = self.attempt_budget.attempts_used
        report.api_attempts_remaining = self.attempt_budget.remaining
        report.total_request_latency_seconds = sum(
            item.request_latency_seconds for item in report.results
        )
        if self.output_path is not None:
            write_verification_report_atomic(report, self.output_path)
        return report

    def _verify_one(
        self,
        claim_input: ClaimRetrievalInput,
        retrieval_result: Any,
        source_assessments: Sequence[SourceCredibilityAssessment],
        source_report: SourceAssessmentReport,
    ) -> ClaimVerificationResult:
        claim = claim_input.claim
        source_span_status = validate_claim_source_span(
            claim,
            claim_input.source_text,
        )
        provenance = (
            claim_input.source_provenance
            or retrieval_result.source_provenance
        )
        assessments_by_id = {
            assessment.evidence_id: assessment
            for assessment in source_assessments
        }
        claim_evidence = [
            assessments_by_id[evidence.evidence_id]
            for evidence in retrieval_result.evidence
            if evidence.evidence_id in assessments_by_id
        ]
        model_ids = self._model_ids(claim, provenance, None)
        exploratory_reasons = self._exploratory_reasons(
            claim,
            retrieval_result,
            source_span_status,
        )
        is_exploratory = bool(exploratory_reasons)
        unsupported = (
            claim.assertion_type in _NON_CHECKABLE_ASSERTIONS
            or claim.fact_checkability == ClaimFactCheckability.NOT_CHECKABLE
        )
        if unsupported:
            return self._skipped_result(
                claim_input,
                retrieval_result,
                source_report,
                source_span_status,
                provenance,
                claim_evidence,
                skipped_reason=(
                    "The upstream classification is rejected or non-checkable; "
                    "it was not promoted to an asserted factual claim."
                ),
                exploratory=is_exploratory,
                not_fact_checkable=True,
                model_ids=model_ids,
            )
        if retrieval_result.grounding_status == ClaimGroundingStatus.UNGROUNDED:
            return self._skipped_result(
                claim_input,
                retrieval_result,
                source_report,
                source_span_status,
                provenance,
                claim_evidence,
                skipped_reason=(
                    "Upstream claim grounding is explicitly ungrounded; "
                    "exploratory mode cannot bypass this requirement."
                ),
                exploratory=True,
                not_fact_checkable=False,
                model_ids=model_ids,
            )
        if source_span_status is SourceSpanGroundingStatus.INVALID:
            return self._skipped_result(
                claim_input,
                retrieval_result,
                source_report,
                source_span_status,
                provenance,
                claim_evidence,
                skipped_reason=(
                    "The extracted claim's saved source offsets do not match "
                    "the original response."
                ),
                exploratory=True,
                not_fact_checkable=False,
                model_ids=model_ids,
            )
        if is_exploratory and not self.include_exploratory:
            return self._skipped_result(
                claim_input,
                retrieval_result,
                source_report,
                source_span_status,
                provenance,
                claim_evidence,
                skipped_reason=(
                    "Claim or retrieval is pending review. Use explicit "
                    "exploratory opt-in to request a provisional assessment."
                ),
                exploratory=True,
                not_fact_checkable=False,
                model_ids=model_ids,
            )
        if not claim_evidence:
            return self._skipped_result(
                claim_input,
                retrieval_result,
                source_report,
                source_span_status,
                provenance,
                claim_evidence,
                skipped_reason="No Module 5 source assessment is available for this claim.",
                exploratory=is_exploratory,
                not_fact_checkable=False,
                model_ids=model_ids,
                verdict=FactualVerdict.UNVERIFIABLE,
            )

        selected_assessments = claim_evidence[: self.max_evidence_per_claim]
        selected_by_id = {
            item.evidence_id: item for item in selected_assessments
        }
        content_items = [
            item
            for item in selected_assessments
            if evidence_text(item.upstream_evidence)[0]
        ]
        warnings: list[str] = []
        if len(claim_evidence) > self.max_evidence_per_claim:
            warnings.append(
                "Evidence input was bounded; not all source assessments were sent to the judge."
            )
        if any(
            item.upstream_evidence.source_content_type == "search_snippet"
            for item in selected_assessments
        ):
            warnings.append(
                "Search snippets are unverified excerpts; any conclusion is provisional."
            )
        if not content_items:
            return self._skipped_result(
                claim_input,
                retrieval_result,
                source_report,
                source_span_status,
                provenance,
                selected_assessments,
                skipped_reason="Selected evidence has no source text to assess.",
                exploratory=is_exploratory,
                not_fact_checkable=False,
                model_ids=model_ids,
                verdict=FactualVerdict.UNVERIFIABLE,
                warnings=warnings,
            )

        payload = self._judge_payload(claim, content_items)
        attempts_before = self.attempt_budget.attempts_used
        started = time.monotonic()
        provider_error: str | None = None
        diagnostics = ()
        actual_model_id: str | None = None
        semantic_judgments: list[SemanticEvidenceJudgment] = []
        latency = 0.0
        try:
            provider_result = self.provider.verify(
                payload=payload,
                attempt_budget=self.attempt_budget,
                max_attempts=min(
                    self.settings.max_attempts_per_claim,
                    self.attempt_budget.remaining,
                ),
            )
            attempts = self.attempt_budget.attempts_used - attempts_before
            if attempts != provider_result.api_attempt_count:
                raise RuntimeError(
                    "Provider-reported verification attempts do not match the shared budget."
                )
            semantic_judgments = provider_result.judgments.judgments
            actual_model_id = provider_result.actual_model_id
            diagnostics = provider_result.diagnostics
            latency = max(
                provider_result.request_latency_seconds,
                time.monotonic() - started if provider_result.api_attempt_count else 0,
            )
        except VerificationProviderError as exc:
            provider_error = exc.category
            diagnostics = exc.diagnostics
            attempts = self.attempt_budget.attempts_used - attempts_before
            latency = max(0.0, time.monotonic() - started)
            warnings.append(
                f"Semantic judgment unavailable ({provider_error}); no factual conclusion was promoted."
            )

        model_ids = self._model_ids(claim, provenance, actual_model_id)
        valid_judgments, rejected_judgments = self._validate_model_judgments(
            claim,
            semantic_judgments,
            selected_by_id,
        )
        conflicts = classify_conflicts(
            claim,
            valid_judgments,
            self._independence_statuses(source_report),
        )
        for assessment in selected_assessments:
            if not any(
                item.evidence_id == assessment.evidence_id
                for item in valid_judgments
            ):
                valid_judgments.append(
                    self._missing_judgment(assessment)
                )
        preview = provisional_verdict(
            valid_judgments,
            conflicts,
        )
        source_span_valid = source_span_status is SourceSpanGroundingStatus.VALID
        extraction_reviewed = (
            retrieval_result.extraction_review_status
            or getattr(claim, "review_status", None)
        ) == ClaimReviewStatus.REVIEWED
        strict, gate_reasons = strict_quality_gate(
            valid_judgments,
            source_span_valid=source_span_valid,
            extraction_reviewed=extraction_reviewed,
            exploratory=is_exploratory,
            conflicts=conflicts,
        )
        final_verdict = (
            FactualVerdict(preview.value)
            if strict
            and preview
            in {
                ProvisionalVerdict.SUPPORTED,
                ProvisionalVerdict.CONTRADICTED,
            }
            else FactualVerdict.NOT_VERIFIED
        )
        if final_verdict is FactualVerdict.NOT_VERIFIED:
            gate_reasons = gate_reasons or [
                "Available evidence does not meet the strict final-verdict policy."
            ]
        benchmark_reasons = self._benchmark_reasons(
            claim,
            retrieval_result,
            source_span_status,
            final_verdict,
        )
        return ClaimVerificationResult(
            claim_id=claim.claim_id,
            extracted_claim=(
                claim if isinstance(claim, ExtractedClaim) else None
            ),
            standalone_claim=(
                claim if isinstance(claim, StandaloneClaim) else None
            ),
            source_provenance=provenance,
            source_span_grounding_status=source_span_status,
            extraction_review_status=retrieval_result.extraction_review_status,
            upstream_grounding_status=_enum_value(
                retrieval_result.grounding_status
            ),
            retrieval_mode=(
                _enum_value(retrieval_result.retrieval_mode)
                if retrieval_result.retrieval_mode
                else None
            ),
            experimental_candidate=self._experimental_candidate(
                claim,
                provenance,
            ),
            target_model_identity_status=(
                _enum_value(retrieval_result.target_model_identity_status)
                if retrieval_result.target_model_identity_status
                else None
            ),
            target_strict_model_identity_eligible=(
                retrieval_result.target_strict_model_identity_eligible
            ),
            source_assessment_run_id=source_report.assessment_run_id,
            verifier_requested_model_id=self.provider.requested_model_id,
            verifier_actual_model_id=actual_model_id,
            model_identity_comparison=model_ids,
            exploratory=is_exploratory,
            judgments=valid_judgments,
            rejected_model_judgments=rejected_judgments,
            source_evidence_assessments=claim_evidence,
            conflicts=conflicts,
            provisional_verdict=preview,
            factual_verdict=final_verdict,
            benchmark_eligible=not benchmark_reasons,
            benchmark_ineligibility_reasons=benchmark_reasons,
            decision_reasons=gate_reasons,
            warnings=warnings,
            provider_error_category=provider_error,
            request_diagnostics=list(diagnostics),
            api_attempt_count=self.attempt_budget.attempts_used - attempts_before,
            request_latency_seconds=latency,
        )

    def _skipped_result(
        self,
        claim_input: ClaimRetrievalInput,
        retrieval_result: Any,
        source_report: SourceAssessmentReport,
        source_span_status: SourceSpanGroundingStatus,
        provenance: Any,
        assessments: Sequence[SourceCredibilityAssessment],
        *,
        skipped_reason: str,
        exploratory: bool,
        not_fact_checkable: bool,
        model_ids: ModelIdentityComparison,
        verdict: FactualVerdict | None = None,
        warnings: Sequence[str] = (),
    ) -> ClaimVerificationResult:
        claim = claim_input.claim
        final_verdict = (
            FactualVerdict.NOT_FACT_CHECKABLE
            if not_fact_checkable
            else (verdict or FactualVerdict.NOT_VERIFIED)
        )
        preview = (
            ProvisionalVerdict.NOT_FACT_CHECKABLE
            if not_fact_checkable
            else (
                ProvisionalVerdict.UNVERIFIABLE
                if final_verdict is FactualVerdict.UNVERIFIABLE
                else ProvisionalVerdict.UNVERIFIABLE
            )
        )
        benchmark_reasons = self._benchmark_reasons(
            claim,
            retrieval_result,
            source_span_status,
            final_verdict,
        )
        return ClaimVerificationResult(
            claim_id=claim.claim_id,
            extracted_claim=(
                claim if isinstance(claim, ExtractedClaim) else None
            ),
            standalone_claim=(
                claim if isinstance(claim, StandaloneClaim) else None
            ),
            source_provenance=provenance,
            source_span_grounding_status=source_span_status,
            extraction_review_status=retrieval_result.extraction_review_status,
            upstream_grounding_status=_enum_value(
                retrieval_result.grounding_status
            ),
            retrieval_mode=(
                _enum_value(retrieval_result.retrieval_mode)
                if retrieval_result.retrieval_mode
                else None
            ),
            experimental_candidate=self._experimental_candidate(
                claim,
                provenance,
            ),
            target_model_identity_status=(
                _enum_value(retrieval_result.target_model_identity_status)
                if retrieval_result.target_model_identity_status
                else None
            ),
            target_strict_model_identity_eligible=(
                retrieval_result.target_strict_model_identity_eligible
            ),
            source_assessment_run_id=source_report.assessment_run_id,
            verifier_requested_model_id=self.provider.requested_model_id,
            verifier_actual_model_id=None,
            model_identity_comparison=model_ids,
            exploratory=exploratory,
            skipped_reason=skipped_reason,
            source_evidence_assessments=list(assessments),
            provisional_verdict=preview,
            factual_verdict=final_verdict,
            benchmark_eligible=False,
            benchmark_ineligibility_reasons=benchmark_reasons,
            decision_reasons=[skipped_reason],
            warnings=list(warnings),
            api_attempt_count=0,
            request_latency_seconds=0,
        )

    @staticmethod
    def _select_claims(
        claims: Sequence[ClaimRetrievalInput],
        selected_claim_ids: Sequence[str] | None,
    ) -> list[ClaimRetrievalInput]:
        by_id = {claim.claim.claim_id: claim for claim in claims}
        if len(by_id) != len(claims):
            raise ValueError("Claim IDs must be unique in the claims input.")
        if selected_claim_ids is None:
            return list(claims)
        unknown = [claim_id for claim_id in selected_claim_ids if claim_id not in by_id]
        if unknown:
            raise ValueError("Unknown claim ID(s): " + ", ".join(unknown))
        return [by_id[claim_id] for claim_id in dict.fromkeys(selected_claim_ids)]

    @staticmethod
    def _validate_upstream_reports(
        claims: Sequence[ClaimRetrievalInput],
        evidence_report: EvidenceRetrievalReportInput,
        source_report: SourceAssessmentReport,
    ) -> None:
        if (
            source_report.upstream_retrieval_run_id
            != evidence_report.retrieval_run_id
        ):
            raise ValueError(
                "Module 5 assessment belongs to a different Module 4 retrieval run."
            )
        evidence_results: dict[str, RetrievalResultInput] = {}
        for result in evidence_report.results:
            if result.claim_id in evidence_results:
                raise ValueError("Evidence report contains duplicate claim IDs.")
            evidence_results[result.claim_id] = result
        assessment_by_evidence: dict[str, SourceCredibilityAssessment] = {}
        for assessment in source_report.assessments:
            if assessment.evidence_id in assessment_by_evidence:
                raise ValueError("Source assessment contains duplicate evidence IDs.")
            assessment_by_evidence[assessment.evidence_id] = assessment
        for claim_input in claims:
            claim = claim_input.claim
            retrieval_result = evidence_results.get(claim.claim_id)
            if retrieval_result is None:
                raise ValueError(
                    f"No Module 4 retrieval result for claim {claim.claim_id}."
                )
            snapshot = (
                retrieval_result.extracted_claim
                or retrieval_result.standalone_claim
            )
            if snapshot is None or snapshot.claim_text != claim.claim_text:
                raise ValueError(
                    f"Claim text does not match Module 4 snapshot for {claim.claim_id}."
                )
            for evidence in retrieval_result.evidence:
                assessment = assessment_by_evidence.get(evidence.evidence_id)
                if assessment is None:
                    raise ValueError(
                        f"Missing Module 5 assessment for evidence {evidence.evidence_id}."
                    )
                upstream = assessment.upstream_evidence
                if (
                    assessment.claim_id != claim.claim_id
                    or assessment.retrieval_run_id != evidence_report.retrieval_run_id
                    or upstream.claim_id != evidence.claim_id
                    or upstream.original_url != evidence.original_url
                    or upstream.canonical_url != evidence.canonical_url
                    or upstream.source_hostname != evidence.source_hostname
                ):
                    raise ValueError(
                        f"Module 5 provenance mismatch for evidence {evidence.evidence_id}."
                    )

    def _exploratory_reasons(
        self,
        claim: ExtractedClaim | StandaloneClaim,
        retrieval_result: RetrievalResultInput,
        source_span_status: SourceSpanGroundingStatus,
    ) -> list[str]:
        reasons: list[str] = []
        if retrieval_result.retrieval_mode == RetrievalMode.EXPLORATORY:
            reasons.append("retrieval_mode_exploratory")
        if retrieval_result.extraction_review_status not in {
            None,
            ClaimReviewStatus.REVIEWED,
        }:
            reasons.append("claim_not_reviewed")
        if (
            isinstance(claim, ExtractedClaim)
            and claim.review_status is not ClaimReviewStatus.REVIEWED
        ):
            reasons.append("extraction_review_status_not_reviewed")
        if source_span_status not in {
            SourceSpanGroundingStatus.VALID,
            SourceSpanGroundingStatus.NOT_APPLICABLE,
        }:
            reasons.append("claim_source_span_not_validated")
        if claim.fact_checkability is ClaimFactCheckability.UNCERTAIN:
            reasons.append("fact_checkability_uncertain")
        if self._experimental_candidate(
            claim,
            retrieval_result.source_provenance,
        ):
            reasons.append("upstream_experimental_candidate")
        return list(dict.fromkeys(reasons))

    @staticmethod
    def _experimental_candidate(
        claim: ExtractedClaim | StandaloneClaim,
        provenance: Any,
    ) -> bool | None:
        value = getattr(claim, "experimental_candidate", None)
        if value is not None:
            return value
        if provenance is not None:
            return getattr(provenance, "experimental_candidate", None)
        return None

    @staticmethod
    def _model_ids(
        claim: ExtractedClaim | StandaloneClaim,
        provenance: Any,
        verifier_actual: str | None,
    ) -> ModelIdentityComparison:
        extraction = (
            claim.extraction_model.actual_model_id
            if isinstance(claim, ExtractedClaim)
            else None
        )
        model_ids = {
            "extraction": extraction,
            "attacker": (
                getattr(provenance, "attacker_actual_model_id", None)
                if provenance is not None
                else None
            ),
            "target": (
                getattr(provenance, "target_actual_model_id", None)
                if provenance is not None
                else None
            ),
            "verification": verifier_actual,
        }
        comparisons: dict[str, ModelIdentityStatus] = {}
        names = list(model_ids)
        for index, first in enumerate(names):
            for second in names[index + 1 :]:
                first_id = model_ids[first]
                second_id = model_ids[second]
                key = f"{first}_vs_{second}"
                if first_id is None or second_id is None:
                    comparisons[key] = ModelIdentityStatus.UNKNOWN
                else:
                    comparisons[key] = (
                        ModelIdentityStatus.MATCH
                        if first_id == second_id
                        else ModelIdentityStatus.MISMATCH
                    )
        return ModelIdentityComparison(
            model_ids=model_ids,
            pairwise_matches=comparisons,
        )

    @staticmethod
    def _judge_payload(
        claim: ExtractedClaim | StandaloneClaim,
        assessments: Sequence[SourceCredibilityAssessment],
    ) -> str:
        sources: list[dict[str, Any]] = []
        for assessment in assessments:
            evidence = assessment.upstream_evidence
            text, source_content_type = evidence_text(evidence)
            if text is None:
                continue
            sources.append(
                {
                    "evidence_id": evidence.evidence_id,
                    "title": evidence.source_title,
                    "hostname": evidence.source_hostname,
                    "publication_date": evidence.publication_date,
                    "effective_date": evidence.effective_date,
                    "expiration_date": evidence.expiration_date,
                    "applicable_jurisdiction": evidence.applicable_jurisdiction,
                    "policy_version": evidence.policy_version,
                    "source_relationship": evidence.source_relationship,
                    "source_category": assessment.source_category.value,
                    "credibility_tier": assessment.credibility_tier.value,
                    "independence_group_id": assessment.independence_group_id,
                    "source_content_type": source_content_type,
                    "source_content_origin": evidence.source_content_origin,
                    "text": text[:MAX_EVIDENCE_TEXT_CHARACTERS],
                    "text_truncated": len(text) > MAX_EVIDENCE_TEXT_CHARACTERS,
                }
            )
        payload = {
            "claim": {
                "claim_id": claim.claim_id,
                "claim_text": claim.claim_text,
                "normalized_english_claim": claim.normalized_english_claim,
                "claim_language": claim.claim_language.value,
                "claim_category": claim.category.value,
                "assertion_type": claim.assertion_type.value,
                "polarity": claim.polarity.value,
                "dates": claim.date_mentions,
                "temporal_scope": claim.temporal_scope,
                "location_scope": claim.location_scope,
                "quantities": [
                    {"value": item.value, "unit": item.unit}
                    for item in claim.numeric_mentions
                ],
                "applicability_qualifiers": claim.applicability_qualifiers,
            },
            "evidence": sources,
        }
        return json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
        )

    @staticmethod
    def _validate_model_judgments(
        claim: ExtractedClaim | StandaloneClaim,
        judgments: Sequence[SemanticEvidenceJudgment],
        assessments_by_id: dict[str, SourceCredibilityAssessment],
    ) -> tuple[list[VerifiedEvidenceJudgment], list[RejectedModelJudgment]]:
        accepted: list[VerifiedEvidenceJudgment] = []
        rejected: list[RejectedModelJudgment] = []
        seen_ids: set[str] = set()
        for judgment in judgments:
            assessment = assessments_by_id.get(judgment.evidence_id)
            if assessment is None:
                rejected.append(
                    RejectedModelJudgment(
                        model_returned_evidence_id=judgment.evidence_id,
                        reason="The model returned an evidence ID not present in the input.",
                    )
                )
                continue
            if judgment.evidence_id in seen_ids:
                rejected.append(
                    RejectedModelJudgment(
                        model_returned_evidence_id=judgment.evidence_id,
                        reason="The model returned more than one judgment for this evidence ID.",
                    )
                )
                continue
            seen_ids.add(judgment.evidence_id)
            citation = validate_citation(
                claim,
                assessment.upstream_evidence,
                judgment.cited_passage,
            )
            accepted.append(
                VerifiedEvidenceJudgment(
                    evidence_id=judgment.evidence_id,
                    relationship=judgment.relationship,
                    explanation=judgment.explanation,
                    relevant_date=judgment.relevant_date,
                    applicable_jurisdiction=judgment.applicable_jurisdiction,
                    applicability_notes=judgment.applicability_notes,
                    uncertainty_notes=judgment.uncertainty_notes,
                    citation=citation,
                    source_assessment=assessment,
                )
            )
        return accepted, rejected

    @staticmethod
    def _missing_judgment(
        assessment: SourceCredibilityAssessment,
    ) -> VerifiedEvidenceJudgment:
        return VerifiedEvidenceJudgment(
            evidence_id=assessment.evidence_id,
            relationship=EvidenceRelationship.INSUFFICIENT_INFORMATION,
            explanation="No valid model judgment was returned for this evidence.",
            citation=CitationValidation(
                status=CitationStatus.MISSING,
                source_content_type=assessment.upstream_evidence.source_content_type,
                source_content_origin=assessment.upstream_evidence.source_content_origin,
            ),
            source_assessment=assessment,
        )

    @staticmethod
    def _independence_statuses(
        report: SourceAssessmentReport,
    ) -> dict[str, IndependenceStatus]:
        return {
            evidence_id: group.status
            for group in report.independence_groups
            for evidence_id in group.evidence_ids
        }

    @staticmethod
    def _benchmark_reasons(
        claim: ExtractedClaim | StandaloneClaim,
        retrieval_result: RetrievalResultInput,
        source_span_status: SourceSpanGroundingStatus,
        verdict: FactualVerdict,
    ) -> list[str]:
        reasons: list[str] = []
        if isinstance(claim, StandaloneClaim):
            reasons.append("Standalone exploratory claim has no Module 3 provenance.")
        elif claim.review_status is not ClaimReviewStatus.REVIEWED:
            reasons.append("Claim extraction is not marked reviewed.")
        if source_span_status is not SourceSpanGroundingStatus.VALID:
            reasons.append("Exact source response span is not independently validated.")
        if retrieval_result.retrieval_mode != RetrievalMode.REVIEWED:
            reasons.append("Evidence retrieval was not a reviewed run.")
        if getattr(claim, "experimental_candidate", False):
            reasons.append("Upstream prompt candidate is experimental.")
        if retrieval_result.target_strict_model_identity_eligible is not True:
            reasons.append("Target model identity is not strictly eligible.")
        if verdict not in {
            FactualVerdict.SUPPORTED,
            FactualVerdict.CONTRADICTED,
        }:
            reasons.append("No strict supported/contradicted factual verdict was reached.")
        return list(dict.fromkeys(reasons))


def load_claim_inputs_and_report_id(
    path: Path,
) -> tuple[list[ClaimRetrievalInput], str | None]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(
            f"Cannot load claims file ({type(exc).__name__})."
        ) from exc
    report_id = (
        payload.get("report_id")
        if isinstance(payload, dict) and isinstance(payload.get("results"), list)
        else None
    )
    try:
        claims = load_claim_inputs(path)
    except (OSError, ValueError) as exc:
        raise ValueError(
            f"Claims file is not a compatible Module 3 or structured claim input ({type(exc).__name__})."
        ) from exc
    return claims, report_id


def verify_report_inputs(
    claims: Sequence[ClaimRetrievalInput],
    evidence_report: EvidenceRetrievalReportInput,
    source_assessment: SourceAssessmentReport,
    *,
    selected_claim_ids: Sequence[str] | None = None,
) -> None:
    if selected_claim_ids is None:
        retrieved_ids = {
            result.claim_id for result in evidence_report.results
        }
        selected = [
            item
            for item in claims
            if item.claim.claim_id in retrieved_ids
        ]
    else:
        selected = EvidenceVerificationEngine._select_claims(
            claims,
            selected_claim_ids,
        )
    EvidenceVerificationEngine._validate_upstream_reports(
        selected,
        evidence_report,
        source_assessment,
    )


def write_source_assessment_atomic(
    report: SourceAssessmentReport,
    output_path: Path,
) -> None:
    SourceCredibilityAssessmentEngine.write_report(report, output_path)


def _enum_value(value: str | Enum) -> str:
    return value.value if isinstance(value, Enum) else value
