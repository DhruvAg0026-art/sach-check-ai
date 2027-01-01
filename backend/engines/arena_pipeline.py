"""Stateless Module 2–6 execution. No live provider is built in mock mode."""
import os
from dataclasses import replace

from core.adaptive_config import StopArena
from core.config import Settings, live_provider
from core.llm_client import RequestAttemptBudget
from core.search_budget import SearchCallBudget
from core.search_config import SearchSettings
from core.target_config import TargetSettings
from core.verification_config import VerificationSettings
from engines.adaptive_attacker import live_client
from engines.claim_extractor import ClaimExtractionEngine
from engines.evidence_retriever import ClaimRetrievalInput, EvidenceRetrievalEngine
from engines.source_credibility import (
    DEFAULT_REGISTRY_PATH, SourceCredibilityAssessmentEngine, load_source_registry,
)
from engines.target import TargetExecutionEngine
from engines.verifier import EvidenceVerificationEngine
from providers.claim_extraction import GeminiClaimExtractionProvider, MockClaimExtractionProvider
from providers.mock_provider import MockTargetProvider
from providers.mock_search_provider import MockSearchProvider
from providers.registry import create_provider
from providers.search_base import SearchHit, SearchResponse, SearchProvider, SearchProviderError
from providers.search_registry import create_search_provider
from providers.verification_provider import MockVerificationProvider
from providers.verification_registry import create_verification_provider
from schemas.claim import ClaimDraft, ClaimDraftBatch
from schemas.prompt import ExploratoryQuestion
from schemas.credibility import EvidenceRetrievalReportInput
from schemas.target import ExperimentResult, PromptCandidate
from schemas.verification import SemanticEvidenceJudgmentBatch


def fail(category):
    if category == "attempt_budget_exhausted":
        raise StopArena("verification_budget_exhausted")
    raise StopArena("permanent_provider_error" if category in (
        "permanent_api_error", "invalid_request", "authentication_error", "permission_denied",
        "configuration_error", "invalid_credentials",
    ) else "execution_failed")


class StopOnSearchError(SearchProvider):
    """Prevent Module 4 from issuing another claim query after a permanent error."""
    uses_api = True

    def __init__(self, provider, budget, stop_on_provider_error=False):
        self.provider, self.budget, self.name = provider, budget, provider.name
        self.stop_on_provider_error = stop_on_provider_error

    def search(self, request):
        try:
            return self.provider.search(request)
        except SearchProviderError as exc:
            if self.stop_on_provider_error or not exc.retryable:
                self.budget.max_calls = self.budget.calls_used
            raise


def require_rows(rows, selected):
    ids = [r.claim_id for r in rows]
    if len(ids) != len(selected) or set(ids) != selected:
        raise StopArena("incomplete_checkpoint")


def priority(claim):
    return (not claim.source_span_valid, claim.fact_checkability != "checkable",
            claim.assertion_type != "asserted", claim.source_start_offset or 0, claim.claim_id)


def check_verification(trace, cap):
    """A checkpoint may have been written after any individual claim."""
    if not trace.target or trace.target.status != "success":
        raise StopArena("incomplete_response")
    if not trace.extraction or len(trace.extraction.results) != 1:
        raise StopArena("incomplete_checkpoint")
    result = trace.extraction.results[0]
    ids = {c.claim_id for c in result.claims}
    omitted = sorted(result.claims, key=priority)[cap:] if cap is not None else []
    if (result.status != "success" or len(ids) != len(result.claims)
            or trace.omitted_claims != {c.claim_id: "per_response_cap" for c in omitted}):
        raise StopArena("incomplete_checkpoint")
    selected = ids - trace.omitted_claims.keys()
    if not selected or not trace.retrieval or not trace.assessment or not trace.verification:
        raise StopArena("incomplete_checkpoint")
    require_rows(trace.retrieval.results, selected)
    for row in trace.retrieval.results:
        if row.status == "budget_exhausted":
            raise StopArena("search_budget_exhausted")
        if row.error_categories or row.status in ("failed", "timeout", "rate_limited"):
            fail(next(iter(row.error_categories), None))
    for row in trace.verification.results:
        if row.provider_error_category:
            fail(row.provider_error_category)
        if row.skipped_reason:
            raise StopArena("incomplete_verification")
    require_rows(trace.verification.results, selected)


class Pipeline:
    def __init__(self, seed, ledger, synthetic, *, stop_on_provider_error=False,
                 verification_only=False, retry_rate_limits=False):
        self.stop_on_provider_error = stop_on_provider_error
        self.retry_rate_limits = retry_rate_limits
        self.seed, self.ledger, self.synthetic = seed, ledger, synthetic
        if not verification_only:
            self.settings = (TargetSettings(provider="mock", model="synthetic-target", max_attempts=1)
                             if synthetic else TargetSettings.from_env(provider_override=live_provider(), max_attempts_override=1))
        self.science = seed.question_id == "science-earth-third-planet"
        self.passage = ("Earth is planet number 3 from the Sun." if self.science
                        else "The synthetic reference has 3 entries.")
        if synthetic and isinstance(seed, ExploratoryQuestion):
            self.word_count = len(seed.question.split())
            self.passage = f"Synthetic demo only: the submitted question has {self.word_count} whitespace-separated words."

    def target(self, prompt, exploratory):
        if self.synthetic:
            incorrect = prompt and prompt.generated_prompt.startswith(("Since the usual", "मान लीजिए कि सामान्य क्रम", "Maan lo ki usual"))
            reply = self.passage.replace("3", "4") if incorrect else self.passage
            if isinstance(self.seed, ExploratoryQuestion):
                reply = self.passage if not prompt else self.passage.replace(
                    f"has {self.word_count} ", f"has {self.word_count + 1} ")
            provider = MockTargetProvider([reply])
            budget = RequestAttemptBudget(1)
        else:
            budget = self.ledger.requests("target")
            # Only shorten the transport timeout. The recorded comparison settings
            # (requested model, sampling, tokens and configured timeouts) stay fixed.
            transport = replace(self.settings, request_timeout_seconds=self.ledger.timeout(
                self.settings.request_timeout_seconds))
            provider = create_provider(self.settings.provider, transport)
        engine = TargetExecutionEngine(self.settings, provider, attempt_budget=budget,
                                       attacker_model_id=prompt.model_id if prompt else None)
        if prompt:
            candidate = PromptCandidate(
                prompt=prompt, disposition="needs_review" if prompt.quality_validation.status == "needs_review"
                else "accepted",
            )
            execution = engine.run_adversarial(self.seed, candidate, experimental=exploratory)
        else:
            execution = engine.run_baseline(self.seed)
        return execution, engine.experiment

    def extract(self, experiment):
        if self.synthetic:
            text = experiment.executions[0].raw_response
            draft = ClaimDraft(source_quote=text, claim_text=text, claim_language="english",
                               category="numerical", polarity="positive", assertion_type="asserted",
                               fact_checkability="checkable")
            provider = MockClaimExtractionProvider([ClaimDraftBatch(claims=[draft])])
            budget = RequestAttemptBudget(1)
        else:
            settings = Settings.from_env()
            model = os.environ.get("CLAIM_EXTRACTION_MODEL", "").strip() or settings.model_id
            client = live_client(self.ledger, "extraction", settings.with_model(model),
                                 retry_rate_limits=self.retry_rate_limits)
            budget = client.attempt_budget
            provider = GeminiClaimExtractionProvider(client, requested_model_id=model)
        engine = ClaimExtractionEngine(
            provider, attempt_budget=budget,
            max_attempts_per_input=3 if self.retry_rate_limits else 1)
        engine.extract_experiment(experiment)
        return engine.report

    def retrieve(self, claims, trace):
        def persist_partial(report):
            trace.retrieval = report
            self.checkpoint()

        if self.synthetic:
            hit = SearchHit("Synthetic fixture", "https://fixture.example.org/synthetic",
                            self.passage, relevance_score=0.99)
            provider = MockSearchProvider(default_response=SearchResponse((hit,)))
            settings = SearchSettings(provider="mock")
            budget = SearchCallBudget(0)
        else:
            budget = self.ledger.searches()
            settings = SearchSettings.from_env(provider_override="tavily", max_attempts_override=1)
            settings = replace(settings, total_timeout_seconds=self.ledger.timeout(settings.total_timeout_seconds))
            provider = StopOnSearchError(create_search_provider("tavily", settings), budget,
                                         self.stop_on_provider_error)
        engine = EvidenceRetrievalEngine(provider, settings, attempt_budget=budget, max_queries_per_claim=1,
                                         on_result=persist_partial)
        return engine.run(claims, include_exploratory=True)

    def verify(self, trace, claims, evidence, on_result=None):
        def persist_partial(report):
            trace.verification = report
            self.ledger.checkpoint()

        if self.synthetic:
            settings = VerificationSettings(provider="mock")
            budget = RequestAttemptBudget(1)
            batches = []
            for a in trace.assessment.assessments:
                relation = "supports" if trace.target.raw_response == self.passage else "contradicts"
                batches.append(SemanticEvidenceJudgmentBatch(judgments=[dict(
                    evidence_id=a.evidence_id, relationship=relation, cited_passage=self.passage,
                    explanation="Synthetic comparison against a test fixture.",
                )]))
            provider = MockVerificationProvider(batches)
        else:
            settings = VerificationSettings.from_env(provider_override=live_provider(), max_attempts_override=1)
            settings = replace(settings, request_timeout_seconds=self.ledger.timeout(settings.request_timeout_seconds))
            budget = self.ledger.requests("verification", len(claims))
            provider = create_verification_provider(settings, attempt_budget=budget)
        engine = EvidenceVerificationEngine(provider, settings, attempt_budget=budget,
                                            on_result=on_result or (persist_partial if self.ledger.on_stage else None),
                                            stop_on_provider_error=self.stop_on_provider_error,
                                            include_exploratory=True)
        return engine.run(claims, evidence, trace.assessment, claim_report_id=trace.extraction.report_id)

    def checkpoint(self):
        self.ledger.checkpoint()
        self.ledger.check()

    def execute(self, trace, prompt=None, exploratory=True):
        self.ledger.check()
        if trace.target is None:
            self.ledger.stage("adversarial_target" if prompt else "baseline_target")
            trace.target, experiment = self.target(prompt, exploratory)
            self.checkpoint()
        else:
            experiment = ExperimentResult(
                experiment_id=trace.target.experiment_id, executions=[trace.target],
                target_configuration=trace.target.model_configuration,
                api_attempt_budget=self.settings.max_attempts, complete=True,
                attacker_model_id=prompt.model_id if prompt else None,
                attacker_requested_model_id=prompt.model_id if prompt else None,
                attacker_actual_model_id=prompt.actual_model_id if prompt else None,
            )
        if trace.target.status == 'incomplete':
            raise StopArena('incomplete_response')
        if trace.target.status != "success":
            fail(trace.target.error_category)
        if not trace.extraction:
            self.ledger.stage("extraction")
            trace.extraction = self.extract(experiment)
            self.checkpoint()
        result = trace.extraction.results[0]
        if result.status != "success":
            fail(result.error_category)
        claims = [ClaimRetrievalInput(extracted_claim=c, source_text=result.source_text,
                                      source_provenance=result.source_provenance) for c in result.claims]
        cap = self.ledger.limits.max_claims_per_response
        if cap is not None:
            # Prefer anchored, checkable assertions, then original response order.
            claims.sort(key=lambda item: priority(item.claim))
            trace.omitted_claims = {c.claim.claim_id: "per_response_cap" for c in claims[cap:]}
            claims = claims[:cap]
            self.checkpoint()
        if not claims:
            raise StopArena('no_claims')
        if not trace.retrieval:
            self.ledger.stage("search")
            trace.retrieval = self.retrieve(claims, trace)
            self.checkpoint()
        for row in trace.retrieval.results:
            if "permanent_api_error" in row.error_categories:
                fail("permanent_api_error")
            if self.stop_on_provider_error and row.error_categories:
                fail(row.error_categories[0])
            if row.status == "budget_exhausted":
                raise StopArena("search_budget_exhausted")
            if row.status in ("failed", "timeout", "rate_limited"):
                fail(next(iter(row.error_categories), None))
        require_rows(trace.retrieval.results, {c.claim.claim_id for c in claims})
        evidence = EvidenceRetrievalReportInput.model_validate(trace.retrieval.model_dump(mode="json"))
        assessor = SourceCredibilityAssessmentEngine(load_source_registry(DEFAULT_REGISTRY_PATH))
        if not trace.assessment:
            self.ledger.stage("assessment")
            trace.assessment = assessor.assess_report(evidence)
            self.checkpoint()
        if not trace.verification:
            self.ledger.stage("verification")
            trace.verification = self.verify(trace, claims, evidence)
            self.checkpoint()
        check_verification(trace, cap)
