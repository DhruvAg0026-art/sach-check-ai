"""Plan first, preserve partial artifacts and independently evaluate every generated answer."""
import time

from core.adaptive_config import Ledger, StopArena, Usage
from core.llm_client import LLMClientError
from engines.arena_orchestrator import save
from engines.repair_planner import digest, plan
from engines.repair_validator import authorized_draft, validate
from engines.retest_engine import assisted, evaluate
from providers.repair_provider import GeminiRepairProvider, MockRepairProvider
from schemas.repair import RepairReport


def run_repair(data, settings, limits, output, *, mode="A", include_exploratory=False,
               ledger=None, usage=None, provider=None, target_provider=None, live_synthetic_fixture=False,
               writer=save):
    """An active arena passes its Ledger. A saved arena passes its cumulative Usage."""
    if output.exists() or output.suffix.lower() != ".json":
        raise ValueError("Supply a new JSON report path")
    if ledger is not None:
        limits, usage = ledger.limits, ledger.usage
    usage = usage or Usage()
    t = data.target
    decisions = plan(data)
    if live_synthetic_fixture and not (
        data.synthetic and mode == "A" and settings.provider == "gemini" and settings.max_attempts == 1
        and t.seed_id == "synthetic-mass" and t.provider == "mock"
        and len(decisions) == 1 and decisions[0].action == "correct"
        and limits.max_gemini_attempts <= 3 and limits.max_search_attempts == 0
        and all(limits.stage_limits.get(k) == 1 for k in ("repair", "extraction", "verification"))
    ):
        raise ValueError("Only the bounded synthetic mass fixture can opt into live repair")
    original = next(r for r in data.extraction.results if r.source_provenance.execution_id == t.execution_id)
    source_synthetic = (data.synthetic or t.provider == "mock"
                        or data.verification.provider_configuration.provider == "mock"
                        or data.extraction.model_configuration.provider == "mock"
                        or data.retrieval.provider_configuration.provider == "mock")
    synthetic = source_synthetic or settings.provider == "mock"
    exploratory = (synthetic or t.experimental_candidate or not t.strict_model_identity_eligible
                   or original.source_provenance.language_relation == "cross_language"
                   or any(d.review_required for d in decisions) or mode == "B")
    source_ids = dict(experiment=t.experiment_id, claims=data.extraction.report_id,
                      retrieval=data.retrieval.retrieval_run_id, assessment=data.assessment.assessment_run_id,
                      verification=data.verification.verification_run_id)
    if data.arena_run_id:
        source_ids["arena"] = data.arena_run_id
    report = RepairReport(
        live_synthetic_fixture=live_synthetic_fixture,
        original_execution_id=t.execution_id, original_response=t.raw_response, original_question=t.input_prompt,
        original_target=t, source_ids=source_ids, response_sha256=digest(t.raw_response),
        original_provenance=original.source_provenance, original_extraction_model=original.extraction_model,
        mode=mode, synthetic=synthetic, exploratory=exploratory, settings=settings,
        limits=limits, usage=usage, attempts_before=usage.attempts.copy(), plan=decisions,
    )
    report.comparison.original_claim_ids = [d.claim_id for d in decisions]
    ledger = ledger or Ledger(limits, usage, lambda: None)
    previous = ledger.checkpoint

    def persist():
        ledger.tick()
        report.attempts = {k: n - report.attempts_before.get(k, 0) for k, n in usage.attempts.items()}
        writer(report, output)
        previous()

    ledger.checkpoint = persist
    try:
        persist()
        if not decisions or any(d.action == "human_review_required" for d in decisions):
            report.stop_reason = "human_review_required"
            report.validation = "coverage_or_review_gap"
            return report
        if mode == "A" and all(d.action == "no_change" for d in decisions):
            report.comparison.status = "repair_not_required"
            report.validation = "no_generation_required"
            report.review_status = "upstream_review_pending" if exploratory else "no_change"
            report.stop_reason = "no_change"
            return report
        if exploratory and not include_exploratory:
            raise StopArena("exploratory_opt_in_required")
        if source_synthetic and settings.provider != "mock" and not live_synthetic_fixture:
            raise StopArena("synthetic_input_offline_only")
        ledger.check()
        expected = authorized_draft(t.raw_response, decisions, t.language)
        ledger.stage("repair" if mode == "A" else "assisted_target")
        if mode == "B":
            report.draft = assisted(report, expected, ledger, target_provider)
            report.raw_generated_response = report.draft.answer
        else:
            provider = provider or (MockRepairProvider() if settings.provider == "mock" else GeminiRepairProvider())
            started = time.monotonic()
            try:
                report.draft = provider.generate(report, expected, ledger)
            finally:
                report.generation_latency_seconds = time.monotonic() - started
            report.validation_issues = validate(report.draft, expected, decisions)
            report.local_checks_passed = not report.validation_issues
            if report.validation_issues and settings.provider == "gemini":
                report.validation = "rejected"
                raise StopArena("repair_validation_failed")
        persist()
        ledger.check()
        evaluate(data, report, ledger)
        report.stop_reason = "evaluation_complete"
    except LLMClientError as exc:
        report.diagnostics = list(exc.diagnostics)
        report.stop_reason = exc.error_category
        report.validation = "generation_failed"
    except StopArena as exc:
        report.stop_reason = str(exc)
        if report.validation == "pending":
            report.validation = "incomplete"
    except KeyboardInterrupt:
        report.stop_reason = "cancelled"
    except Exception:
        report.stop_reason = "configuration_or_processing_error"
        raise
    finally:
        ledger.checkpoint = previous
        persist()
    return report
