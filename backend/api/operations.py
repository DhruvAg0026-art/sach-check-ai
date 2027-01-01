"""Thin, bounded adapters. All factual decisions belong to the domain engines."""
from time import monotonic

from api.reports import Problem
from core.adaptive_config import Ledger, Limits, Usage
from core.api_config import ROOT
from core.config import Settings, live_provider
from core.repair_config import RepairSettings
from core.search_config import SearchSettings
from core.target_config import TargetSettings
from core.verification_config import VerificationSettings
from engines.answer_repair import run_repair
from engines.arena_orchestrator import Arena
from engines.arena_pipeline import Pipeline
from engines.attacker import load_seed_questions
from engines.benchmark_engine import evaluate
from engines.evidence_retriever import ClaimRetrievalInput
from schemas.adaptive import ArenaReport
from schemas.api import ArenaRun, BenchmarkRun, Capabilities, RepairRun, Replay
from schemas.benchmark import Dataset
from schemas.credibility import EvidenceRetrievalReportInput
from schemas.repair import Inputs
from schemas.prompt import ExploratoryQuestion, Language


def failure(report):
    reason = getattr(report, "stop_reason", None)
    if reason in ("round_limit", "no_change", "evaluation_complete", "human_review_required"):
        return None
    if reason and "budget" in reason:
        return "budget_exhausted"
    if reason in ("cancelled", "time_limit", "no_eligible_candidate", "repair_validation_failed",
                  "incomplete_response", "incomplete_checkpoint", "incomplete_verification", "no_claims"):
        return reason
    if reason is None:
        reason = next((r.provider_error_category for r in report.results if r.provider_error_category), None)
        if not reason:
            return None
        if "budget" in reason:
            return "budget_exhausted"
    if "timeout" in reason:
        return "timeout"
    if "rate_limit" in reason:
        return "provider_429"
    # Only inspect typed diagnostics. Never echo provider messages.
    def diagnostics(value):
        if isinstance(value, list):
            for item in value:
                yield from diagnostics(item)
        elif isinstance(value, dict):
            if value.get("http_status_code") in (429, 503, 504):
                yield "provider_" + str(value["http_status_code"])
            for k, item in value.items():
                if k in ("error_category", "provider_error_category") and item in ("timeout", "rate_limited"):
                    yield "timeout" if item == "timeout" else "provider_429"
                yield from diagnostics(item)
    return next(diagnostics(report.model_dump()), "provider_failure")


class Operations:
    def __init__(self, config, reports, jobs):
        self.config, self.reports, self.jobs = config, reports, jobs
        self.seeds = {seed.question_id: seed for seed in load_seed_questions()}
        self.dataset = Dataset.model_validate_json((ROOT / "data/benchmark_cases.json").read_bytes())

    def seed(self, identifier):
        if identifier not in self.seeds:
            raise Problem(404, "unknown_seed")
        return self.seeds[identifier]

    def capabilities(self):
        env = self.reports.env
        def configured(factory):
            try:
                return bool(factory())
            except (ValueError, TypeError):
                return False
        family = live_provider(env)
        llm = configured(lambda: Settings.from_env(environ=env))
        target = configured(lambda: TargetSettings.from_env(environ=env, provider_override=family))
        verifier = configured(lambda: VerificationSettings.from_env(environ=env, provider_override=family))
        search = configured(lambda: SearchSettings.from_env(environ=env, provider_override="tavily"))
        repair = configured(lambda: RepairSettings.from_env(family, env).model)
        enabled = self.config.enable_live and self.config.max_gemini_attempts > 0
        return Capabilities(limits=self.config, live_llm_provider=family, providers_configured=dict(
            gemini=bool(env.get("GEMINI_API_KEY")), groq=bool(env.get("GROQ_API_KEY")), tavily=search, target=target, verifier=verifier,
            repair=repair and bool(env.get("REPAIR_" + family.upper() + "_API_KEY") or env.get(family.upper() + "_API_KEY"))),
            direct_repair_ready=enabled and llm and verifier and repair,
            assisted_retest_ready=enabled and llm and verifier and target,
            live_ready=dict(arena=enabled and llm and target and verifier and search
                            and self.config.max_search_attempts > 0,
                            verification=enabled and verifier, repair=enabled and llm and verifier and repair,
                            benchmark=False))

    def submit(self, kind, req):
        config = self.config
        seconds = min(getattr(req, "max_seconds", config.max_job_seconds), config.max_job_seconds)
        if isinstance(req, ArenaRun):
            if req.custom_question:
                self.reports.guard(req.custom_question)
            else:
                self.seed(req.seed_id)
        if req.mode == "live":
            if not config.enable_live:
                raise Problem(403, "live_disabled")
            if kind == "arena" and not req.max_search_attempts:
                raise Problem(422, "search_budget_required")
            caps = self.capabilities()
            ready = (caps.assisted_retest_ready if isinstance(req, RepairRun) and req.repair_mode == "B"
                     else caps.live_ready[kind])
            if not ready:
                raise Problem(409, "provider_not_configured")
        if isinstance(req, RepairRun) and req.repair_mode == "B":
            source = self.reports.get(req.arena_report_id, "arena")[1]
            if not any(r.trace.target and r.trace.target.execution_id == req.execution_id
                       and r.trace.target.execution_type == "adversarial"
                       and r.trace.target.status == "success" and r.trace.verification
                       for r in source.rounds):
                raise Problem(422, "adversarial_execution_required")
        if isinstance(req, Replay):
            self.reports.get(req.report_id, kind)
        return self.jobs.submit(kind, req.mode, seconds, lambda task: self.execute(kind, req, task))

    def execute(self, kind, req, task):
        if isinstance(req, Replay):
            task.stage("read_saved")
            info, _ = self.reports.get(req.report_id, kind)
            task.reports(info.report_id)
            return None
        with self.reports.output(kind, task) as path:
            if isinstance(req, BenchmarkRun):
                task.stage("load_inputs")
                def load(ids, operation):
                    for key in ids:
                        task.check()
                        yield self.reports.get(key, operation)[1]
                arenas = list(load(req.arena_ids, "arena"))
                repairs = list(load(req.repair_ids, "repair"))
                if req.mode == "mock" and (any(a.provider != "mock" for a in arenas)
                                           or any(r.settings.provider != "mock" for r in repairs)):
                    raise Problem(422, "mode_mismatch")
                task.stage("benchmark")
                try:
                    result = evaluate(self.dataset, arenas, repairs, req.max_cases)
                except ValueError:
                    raise Problem(422, "invalid_artifacts")
                self.reports.write(result, path)
                return None
            limits = Limits(max_seconds=task.seconds,
                            max_gemini_attempts=min(req.max_gemini_attempts, self.config.max_gemini_attempts),
                            max_search_attempts=min(req.max_search_attempts, self.config.max_search_attempts))
            mock = req.mode == "mock"
            if isinstance(req, ArenaRun):
                custom = (ExploratoryQuestion(**req.custom_question.model_dump(),
                                              language=req.language or Language.ENGLISH)
                          if req.custom_question else None)
                seed = custom or self.seed(req.seed_id)
                limits.max_rounds = req.max_rounds
                limits.max_claims_per_response = req.max_claims_per_response
                report = ArenaReport(seed_id=seed.question_id, custom_question=custom,
                                     provider="mock" if mock else live_provider(self.reports.env),
                                     synthetic=mock, language=req.language or seed.language,
                                     limits=limits, include_exploratory=True)
                def checkpoint(data, output):
                    task.usage(arena.ledger, Usage())
                    self.reports.write(data, output)
                arena = Arena(seed, report, path, task.cancelled, writer=checkpoint, stop_on_provider_error=True)
                arena.ledger.on_stage = task.stage
                return failure(arena.run())
            task.stage("load_inputs")
            source = self.reports.get(req.arena_report_id, "arena")[1]
            if source.synthetic != mock or source.provider != ("mock" if mock else live_provider(self.reports.env)):
                raise Problem(422, "mode_mismatch")
            traces = [source.baseline, *(r.trace for r in source.rounds)]
            trace = source.baseline if not req.execution_id else next(
                (t for t in traces if t.target and t.target.execution_id == req.execution_id), None)
            if not trace or not all((trace.target, trace.extraction, trace.retrieval, trace.assessment)):
                raise Problem(422, "incomplete_trace")
            if trace.target.status != "success" or trace.extraction.results[0].status != "success":
                raise Problem(422, "incomplete_trace")
            before = source.usage.model_copy(deep=True)
            limits.stage_limits = source.limits.stage_limits
            limits.max_seconds = min(source.limits.max_seconds, task.seconds)
            if not mock and (before.gemini >= limits.max_gemini_attempts or
                             before.attempts.get("search", 0) > limits.max_search_attempts):
                raise Problem(409, "budget_exhausted")
            ledger = Ledger(limits, source.usage, lambda: task.usage(ledger, before), task.cancelled)
            ledger.on_stage = task.stage
            ledger.stop_on_provider_error = True
            ledger.started -= monotonic() - task.start
            ledger.check()
            if isinstance(req, RepairRun):
                if not trace.verification:
                    raise Problem(422, "incomplete_trace")
                task.stage("plan")
                inputs = Inputs(target=trace.target, extraction=trace.extraction,
                                retrieval=EvidenceRetrievalReportInput.model_validate(trace.retrieval.model_dump(mode="json")),
                                assessment=trace.assessment, verification=trace.verification,
                                arena_run_id=source.arena_run_id, synthetic=mock)
                settings = RepairSettings() if mock else RepairSettings.from_env(live_provider(self.reports.env))
                settings.max_attempts = 1
                report = run_repair(inputs, settings, limits, path, ledger=ledger, mode=req.repair_mode,
                                    include_exploratory=True, writer=self.reports.write)
            else:
                task.stage("verification")
                result = trace.extraction.results[0]
                claims = [ClaimRetrievalInput(extracted_claim=c, source_text=result.source_text,
                                              source_provenance=result.source_provenance)
                          for c in result.claims if c.claim_id not in trace.omitted_claims]
                if not claims:
                    raise Problem(422, "no_claims")
                evidence = EvidenceRetrievalReportInput.model_validate(trace.retrieval.model_dump(mode="json"))
                pipeline = Pipeline(source.custom_question or self.seed(source.seed_id), ledger, mock, stop_on_provider_error=True,
                                    verification_only=True)
                report = pipeline.verify(trace, claims, evidence,
                                         on_result=lambda partial: self.reports.write(partial, path))
                self.reports.write(report, path)
            return failure(report)
