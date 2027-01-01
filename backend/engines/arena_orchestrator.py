"""Bounded adaptive rounds with atomic, resumable, self-contained reports."""
import os
import tempfile
import time
from pathlib import Path

from core.config import live_provider
from core.adaptive_config import Ledger, StopArena
from engines.adaptive_attacker import candidates, choose, generate, prompt_key, unsupported_attribution
from engines.arena_feedback import add_evidence
from engines.arena_pipeline import Pipeline, check_verification, fail
from engines.strategy_selector import conclude, feedback, select
from schemas.adaptive import ArenaReport, Round


def save(report, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(report.model_dump_json(indent=2).encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        # Windows readers can briefly hold the previous checkpoint without
        # delete sharing. Retry only the rename, never the provider request.
        for delay in (0, 0.05, 0.15, 0.4, 1.0):
            if delay:
                time.sleep(delay)
            try:
                os.replace(temp, path)
                break
            except PermissionError as exc:
                if getattr(exc, "winerror", None) not in (5, 32, 33) or delay == 1.0:
                    raise
    finally:
        temp.unlink(missing_ok=True)


def resume(path, limits):
    report = ArenaReport.model_validate_json(path.read_bytes())
    if report.fixed_case is not None:
        raise ValueError("Fixed case snapshots are not adaptive resumes.")
    if report.stop_reason in ("permanent_provider_error", "candidate_only"):
        raise ValueError("Completed smoke or permanent failure cannot be replayed")
    if report.synthetic != (report.provider == "mock"):
        raise ValueError("Invalid provider")
    if (limits.max_gemini_attempts < report.usage.gemini
            or limits.max_search_attempts < report.usage.attempts.get("search", 0)
            or limits.max_rounds < len(report.rounds)):
        raise ValueError("Cumulative limits are below prior usage")
    report.limits = limits
    report.stop_reason = "running"
    return report


class Arena:
    def __init__(self, seed, report: ArenaReport, output: Path, cancelled=lambda: False,
                 *, writer=save, stop_on_provider_error=False):
        if report.fixed_case is not None:
            raise ValueError("Use the fixed benchmark runner for a frozen case.")
        if seed.question_id != report.seed_id or report.synthetic != (report.provider == "mock"):
            raise ValueError("Seed or provider mismatch")
        self.seed, self.report, self.output = seed, report, output
        self.ledger = Ledger(report.limits, report.usage, self.persist, cancelled)
        self.writer = writer
        self.stop_on_provider_error = stop_on_provider_error

    def persist(self):
        self.ledger.tick()
        self.writer(self.report, self.output)

    def remember(self, trace):
        if trace.verification:
            for row in trace.verification.results:
                for j in row.judgments:
                    add_evidence(self.report, j.source_assessment.upstream_evidence, row.extracted_claim,
                                 j.citation.cited_passage if j.citation.status == "grounded" else None)

    def step(self, pipeline, item, seen):
        report = self.report
        self.ledger.stage("generation")
        item.generation, item.reported_models = generate(
            self.seed, item.strategy, report.language, self.ledger, report.synthetic, report.semantic
        )
        prompts = candidates(item.generation)
        item.candidate_prompt_ids = [p.prompt_id for p in prompts]
        item.attribution_review_ids = [p.prompt_id for p in prompts if unsupported_attribution(p)]
        self.persist()
        diagnostics = list(item.generation.failed_request_diagnostics)
        for p in prompts:
            if p.quality_validation:
                diagnostics.extend(p.quality_validation.semantic_request_diagnostics)
        for diag in diagnostics:
            if diag.error_category:
                fail(diag.error_category)
        if not report.synthetic and not prompts and item.generation.errors:
            raise StopArena("execution_failed")
        self.ledger.check()
        self.ledger.stage("candidate_selection")
        prompt, exploratory = choose(item.generation, self.seed, item.strategy, report.language,
                                      seen, report.include_exploratory)
        if report.require_quality_pass and prompt.quality_validation.status != "passed":
            raise StopArena("no_eligible_candidate")
        item.selected_prompt_id = prompt.prompt_id
        item.exploratory = (report.custom_question is not None or exploratory or report.synthetic
                            or report.candidate_only or bool(report.inputs))
        seen.update(prompt_key(p.generated_prompt) for p in prompts)
        self.persist()
        if report.candidate_only:
            item.uncertainty = "Candidate only. No target comparison."
            raise StopArena("candidate_only")
        pipeline.execute(item.trace, prompt, item.exploratory)
        self.ledger.stage("feedback")
        self.remember(item.trace)
        item.outcome, item.uncertainty = conclude(item, report.baseline, report.synthetic)
        if report.baseline.omitted_claims or item.trace.omitted_claims:
            item.benchmark_eligible = False
            item.outcome = "inconclusive"
            item.uncertainty = "Incomplete claim coverage."
        rows = item.trace.verification.results if item.trace.verification else []
        signals = feedback(rows)
        if item.outcome == "resistant":
            signals.add("resistant")
        item.observations = sorted(signals)
        item.next_strategy = select(signals, [r.strategy.strategy_id for r in report.rounds])

    def run(self):
        report = self.report
        if not report.synthetic and report.provider != live_provider():
            raise ValueError("Selected provider differs from LLM_PROVIDER.")
        self.persist()
        try:
            self.ledger.check()
            if not report.include_exploratory and any(r.status != "verified" for r in self.seed.evidence_refs):
                raise StopArena("no_eligible_candidate")
            pipeline = None
            if not report.candidate_only:
                pipeline = Pipeline(self.seed, self.ledger, report.synthetic)
                pipeline.stop_on_provider_error = self.stop_on_provider_error
                baseline = report.baseline
                if not baseline.verification:
                    # Never replay a reserved stage whose outcome was lost on interruption.
                    for stage, artifact in (("target", baseline.target), ("extraction", baseline.extraction),
                                            ("search", baseline.retrieval), ("verification", baseline.verification)):
                        if artifact is None and report.usage.attempts.get(stage):
                            raise StopArena("incomplete_checkpoint")
                    pipeline.execute(baseline)
                    self.remember(baseline)
                else:
                    check_verification(baseline, report.limits.max_claims_per_response)
            seen = {prompt_key(self.seed.original_question), *report.prior_prompt_keys}
            for old in report.rounds:
                if old.generation:
                    seen.update(prompt_key(p.generated_prompt) for p in candidates(old.generation))
            while len(report.rounds) < report.limits.max_rounds:
                self.ledger.check()
                previous = report.rounds[-1] if report.rounds else None
                signals = set(report.observations)
                if previous:
                    signals.update(previous.observations)
                if not previous and report.baseline.verification:
                    signals.update(feedback(report.baseline.verification.results) - {"gap"})
                # Recompute from typed signals. Never execute instructions from a checkpoint.
                strategy = select(previous.observations if previous and previous.observations else signals,
                                  [r.strategy.strategy_id for r in report.rounds])
                if not strategy:
                    raise StopArena("no_eligible_candidate")
                number = len(report.rounds) + 1
                item = Round(number=number, iteration=number, strategy=strategy,
                             previous_round=previous.number if previous else None,
                             parent_prompt_id=previous.selected_prompt_id if previous else report.prior_prompt_id)
                report.rounds.append(item)
                started = time.monotonic()
                before = report.usage.attempts.copy()
                try:
                    self.step(pipeline, item, seen)
                except StopArena as stop:
                    if str(stop) in ("execution_failed", "permanent_provider_error"):
                        item.outcome = "execution_failed"
                        item.uncertainty = "Provider failure prevents comparison."
                    raise
                finally:
                    item.duration_seconds = time.monotonic() - started
                    item.attempts = {k: v - before.get(k, 0) for k, v in report.usage.attempts.items()}
                    self.persist()
            report.stop_reason = "round_limit"
        except StopArena as stop:
            report.stop_reason = str(stop)
        except KeyboardInterrupt:
            report.stop_reason = "cancelled"
        except Exception:
            report.stop_reason = "internal_error"
            raise
        finally:
            self.persist()
        return report
