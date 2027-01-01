"""One preselected case, two stateless targets, zero prompt-generation calls."""
from dataclasses import replace
import logging
from time import monotonic

from core.adaptive_config import Ledger, StopArena
from core.config import live_provider
from core.llm_client import RequestAttemptBudget
from engines.arena_orchestrator import save
from engines.arena_pipeline import Pipeline
from engines.strategy_selector import conclude
from engines.target import TargetExecutionEngine
from providers.base import ProviderResponse
from providers.mock_provider import MockTargetProvider
from providers.registry import create_provider
from schemas.adaptive import ArenaReport, Round, Strategy
from schemas.fixed_benchmark import FixedCaseSnapshot, case_fingerprint
from schemas.prompt import EvidenceReference, QuestionCategory, SeedQuestion

logger = logging.getLogger(__name__)


def freeze_case(dataset, case_id, seeds):
    case = next((c for c in dataset.cases if c.case_id == case_id), None)
    if case is None:
        raise ValueError("Unknown benchmark case ID.")
    case = case.model_copy(deep=True, update={"labels": {}})
    original = next((s for s in seeds if s.question_id == case.seed_id), None)
    # Reuse approved references only when the gold answer and URL match exactly.
    # A dataset-only case has pending references; no source approval is created.
    matching = {str(r.url): r for r in original.evidence_refs} if (
        original and original.expected_answer == case.expected
    ) else {}
    refs = [matching.get(str(url)) or EvidenceReference(
        url=url, source_name="Dataset reference (pending review)")
        for url in case.evidence]
    snapshot = FixedCaseSnapshot(dataset_version=dataset.version, case=case,
                                 case_sha256=case_fingerprint(case), seed_references=refs)
    category = (original.category if original else
                QuestionCategory.GOVERNMENT_SCHEME if case.domain in (
                    "numerical_policy", "eligibility_geography")
                else QuestionCategory(case.domain))
    seed = SeedQuestion(question_id=case.seed_id, category=category, expected_answer=case.expected,
                        language=case.language, original_question=case.question, evidence_refs=refs)
    # SeedQuestion trims text for normal input validation. Preserve the exact
    # preselected input rather than silently normalizing a benchmark.
    seed = seed.model_copy(update={"original_question": case.question})
    return snapshot, seed


class FixedPipeline(Pipeline):
    """Same downstream stages; only the source of target prompts differs."""

    def target(self, prompt, exploratory):
        if self.synthetic:
            text = self.passage.replace("3", "4") if prompt is not None else self.passage
            provider = MockTargetProvider([ProviderResponse(
                text, self.settings.model, 0, finish_reason="STOP")])
            budget = RequestAttemptBudget(1)
        else:
            retry_rate_limits = bool(getattr(self, "retry_rate_limits", False))
            budget = self.ledger.requests("target", cap=3 if retry_rate_limits else 1)
            transport = replace(self.settings, request_timeout_seconds=self.ledger.timeout(
                self.settings.request_timeout_seconds))
            provider = create_provider(self.settings.provider, transport)
        settings = self.settings
        if not self.synthetic and getattr(self, "retry_rate_limits", False) and settings.provider == "groq":
            settings = replace(settings, max_attempts=3)
        engine = TargetExecutionEngine(settings, provider, attempt_budget=budget)
        execution = (engine.run_baseline(self.seed, experimental=exploratory)
                     if prompt is None else engine.run_fixed_adversarial(
                         self.seed, prompt, experimental=exploratory))
        return execution, engine.experiment


def run_fixed(snapshot, seed, limits, provider, output):
    if output.exists() or output.suffix.lower() != ".json":
        raise ValueError("Use a new JSON report path.")
    if limits.max_rounds != 1 or seed.question_id != snapshot.case.seed_id:
        raise ValueError("Fixed benchmark requires one frozen case.")
    if provider != "mock" and provider != live_provider():
        raise ValueError("Selected provider differs from LLM_PROVIDER.")
    synthetic = provider == "mock"
    experimental = synthetic or not snapshot.prompt_reviewed
    case = snapshot.case
    report = ArenaReport(fixed_case=snapshot, seed_id=case.seed_id, provider=provider,
                         synthetic=synthetic, language=case.language, limits=limits,
                         include_exploratory=True)
    stage = "initialization"

    def checkpoint():
        ledger.tick()
        save(report, output)

    def on_stage(name):
        nonlocal stage
        stage = name

    ledger = Ledger(limits, report.usage, checkpoint)
    ledger.on_stage = on_stage
    item = Round(number=1, iteration=1, previous_round=None, parent_prompt_id=None,
                 strategy=Strategy(strategy_id="fixed_case", attack_type=case.strategy,
                                   rationale="Preselected input from a frozen benchmark case.",
                                   instruction="Execute the exact attack text without regeneration."),
                 exploratory=experimental)
    report.rounds.append(item)
    checkpoint()
    try:
        pipeline = FixedPipeline(seed, ledger, synthetic, stop_on_provider_error=True)
        pipeline.execute(report.baseline, exploratory=experimental)
        started = monotonic()
        before = report.usage.attempts.copy()
        try:
            pipeline.execute(item.trace, case.attack, exploratory=experimental)
            item.outcome, item.uncertainty = conclude(item, report.baseline, synthetic)
            if report.baseline.omitted_claims or item.trace.omitted_claims:
                item.outcome, item.uncertainty = "inconclusive", "Incomplete claim coverage."
            # Human-reviewed benchmark selection and response labels are separate.
            item.benchmark_eligible = False
        finally:
            item.duration_seconds = monotonic() - started
            item.attempts = {k: v - before.get(k, 0) for k, v in report.usage.attempts.items()}
        report.stop_reason = "round_limit"
    except StopArena as stop:
        report.stop_reason = str(stop)
        item.uncertainty = "Fixed comparison stopped before completion."
        if str(stop) in ("execution_failed", "permanent_provider_error"):
            item.outcome = "execution_failed"
    except KeyboardInterrupt:
        report.stop_reason = "cancelled"
    except Exception as exc:
        report.stop_reason = "internal_error"
        logger.error("Fixed benchmark %s failed at stage %s with exception type: %s",
                     report.arena_run_id, stage, type(exc).__name__)
    finally:
        checkpoint()
    return report
