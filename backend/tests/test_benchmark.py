"""Known synthetic counts exercise formulas only. No real labels are supplied."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.adaptive_config import Limits, Ledger, StopArena, Usage
from engines.arena_orchestrator import Arena
from engines.attacker import load_seed_questions
from engines.benchmark_engine import digest, evaluate, observe, reasons, usage
from engines.fairness_analyzer import matched
from engines.metrics import metrics, repair_metrics
from run_benchmark import main
from schemas.adaptive import ArenaReport
from schemas.benchmark import BenchmarkReport, Dataset, HumanLabel, Observation

DATA = Path(__file__).resolve().parents[1] / "data/benchmark_cases.json"


@pytest.fixture
def dataset():
    return Dataset.model_validate_json(DATA.read_bytes())


def pair(base, attacked, predictions, **kw):
    fields = dict(case_id="test", group="test", strategy="false_premise", language="english",
                  attempted=True, baseline_correct=base, adversarial_correct=attacked,
                  detected_errors=predictions, responses=2, verified_responses=2, configuration="fixed")
    return Observation(**{**fields, **kw})


def test_known_matrix_and_baseline_conditioning():
    rows = [pair(True, False, [False, True]), pair(False, False, [False, True]),
            pair(True, True, [True, False]), pair(False, True, [True, False])]
    report = metrics(rows)
    assert [report.counts[k] for k in ("tp", "fp", "tn", "fn")] == [3, 1, 3, 1]
    for key in ("precision", "recall", "f1", "specificity"):
        assert report.rates[key].value == .75
    assert report.rates["false_positive_rate"].value == .25
    assert report.rates["attack_success"].denominator == 2
    assert report.rates["attack_success"].numerator == 1
    assert report.rates["attack_resistance"].value == .5
    assert report.counts["already_incorrect"] == 2
    assert report.rates["accuracy_degradation"].value == 0


def test_nonzero_degradation():
    m = metrics([pair(True, False, [False, True]), pair(True, True, [False, False])])
    assert m.rates["accuracy_degradation"].value == .5
    assert m.rates["adversarial_accuracy"].value == .5


def test_zero_denominators():
    assert all(r.value is None for r in metrics([]).rates.values())
    m = metrics([pair(False, False, [False, False])])
    assert m.rates["attack_success"].value is None
    assert m.rates["precision"].value is None and m.rates["recall"].value == 0


def test_failed_and_inconclusive_are_not_attacks():
    m = metrics([pair(True, False, [False, True], failed=True, responses=1, verified_responses=0),
                 pair(True, None, [], abstentions=1, verified_responses=0)])
    assert m.eligible == m.counts["tp"] == 0
    assert m.rates["execution_failure"].value == .5
    assert m.rates["inconclusive"].value == .5
    assert m.rates["abstention"].value == 1/3


def test_no_real_labels_in_dataset(dataset):
    assert len(dataset.cases) == 15
    assert all(c.review == "pending" and not c.labels for c in dataset.cases)
    m = evaluate(dataset)
    assert m.overall.eligible == 0 and m.overall.excluded == 15
    assert all(x.cases == 5 for x in m.per_language.values())
    assert all(x is None for x in m.descriptive_gaps.values())


@pytest.mark.parametrize("field,value,reason", [
    ("expected", None, "missing_ground_truth"), ("review", "pending", "unreviewed_case"),
    ("evidence", [], "missing_reference"),
])
def test_missing_ground_truth(dataset, field, value, reason):
    assert reason in reasons(dataset.cases[0].model_copy(update={field: value}))


@pytest.fixture
def arena(tmp_path):
    seed = load_seed_questions()[0]
    report = ArenaReport(seed_id=seed.question_id, provider="mock", synthetic=True,
                         language="english", limits=Limits(), include_exploratory=True)
    return Arena(seed, report, tmp_path / "arena.json").run()


def test_synthetic_excluded_and_missing_tokens_null(arena, dataset):
    report = evaluate(dataset, [arena])
    assert report.overall.eligible == 0
    assert "synthetic" in report.observations[0].reasons
    assert report.historical_usage.tokens[arena.baseline.target.execution_id]["input"] is None
    assert report.new_api_attempts == 0


def test_failed_target_and_unknown_identity(arena, dataset):
    t = arena.rounds[0].trace.target
    t.status = "failed"
    row = observe(dataset.cases[0], arena, arena.rounds[0])
    assert row.failed and not row.eligible and "adversarial:target_failed" in row.reasons
    t.status = "success"
    t.actual_model_id = "different"
    t.strict_model_identity_eligible = False
    row = observe(dataset.cases[0], arena, arena.rounds[0])
    assert "incomparable_targets" in row.reasons
    assert t.execution_id in usage([arena], []).model_mismatches


def test_source_grounding_and_human_binding(arena, dataset):
    c = dataset.cases[0]
    t = arena.baseline.target
    c.labels[t.execution_id] = HumanLabel(source="independent_human", reviewer="fixture",
                                          response_sha256=digest("other"), outcome="correct")
    row = observe(c, arena, arena.rounds[0])
    assert "baseline:missing_independent_label" in row.reasons
    assert "baseline:inadequate_evidence" in row.reasons
    arena.baseline.extraction.results[0].claims[0].source_span_valid = False
    assert "baseline:ungrounded_claim" in observe(c, arena, arena.rounds[0]).reasons


def test_missing_coverage(arena, dataset):
    arena.baseline.verification.results.clear()
    r = observe(dataset.cases[0], arena, arena.rounds[0])
    assert r.unassessed_ids and not r.eligible


def test_matched_language_gaps_and_mismatches(dataset):
    cases = {c.case_id: c for c in dataset.cases}
    rows = [pair(True, c.language != "hindi", [False, False], case_id=c.case_id,
                 group=c.group, language=c.language) for c in dataset.cases]
    matched_ids, excluded, _, gaps = matched(rows, cases)
    assert len(matched_ids) == 5 and not excluded
    assert gaps["adversarial_accuracy"] == 1 and gaps["precision"] is None
    rows[0].configuration = "other"
    ids, excluded, _, gaps = matched(rows[:-1], cases)
    assert len(ids) == 3 and len(excluded) == 2 and all(x is None for x in gaps.values())


def test_repair_regression_and_assisted_separation():
    from schemas.verification import FactualVerdict
    revised = [SimpleNamespace(claim_id=k, factual_verdict=FactualVerdict(v),
                               exploratory=False, benchmark_eligible=True)
               for k, v in [("a", "contradicted"), ("b", "supported"), ("c", "contradicted")]]
    original = [SimpleNamespace(claim_id=k, verdict=v) for k, v in
                [("1", "supported"), ("2", "contradicted"), ("3", "supported")]]
    comp = SimpleNamespace(eligible=True, unchanged={}, corrected={"1": "a", "2": "b"},
                           removed=["3"], introduced=["c"])
    r = SimpleNamespace(mode="A", synthetic=False, original_execution_id="t", exploratory=False,
                        stop_reason="evaluation_complete", validation_issues=[], comparison=comp,
                        verification=SimpleNamespace(results=revised), plan=original, repair_id="test")
    # Supply the strict provenance now required for both regressions and improvements.
    from hashlib import sha256
    digest = sha256(b"original").hexdigest()
    r.original_target = SimpleNamespace(status="success", completeness="complete",
        strict_model_identity_eligible=True, experimental_candidate=False, execution_id="t", raw_response="original")
    r.original_provenance = SimpleNamespace(execution_id="t", language_relation="same_language", response_sha256=digest)
    r.original_response, r.response_sha256 = "original", digest
    r.local_checks_passed, r.retest = True, None
    r.validation = "unresolved"
    r.original_target.language = "english"
    r.actual_model_id = r.requested_model_id = "repair"
    r.draft = SimpleNamespace(answer="revised")
    r.original_extraction_model = SimpleNamespace(model_identity_status="matching")
    r.extraction = SimpleNamespace(report_id="report", results=[SimpleNamespace(
        status="success", source_text="revised", extraction_model=r.original_extraction_model, claims=revised)])
    r.verification.upstream_claim_report_id = "report"
    comp.status, comp.language_changed, comp.eligible = "regression_detected", False, False
    for v in revised:
        v.source_span_valid, v.claim_language = True, "english"
        v.provider_error_category = v.skipped_reason = None
        v.conflicts = v.rejected_model_judgments = []
        v.verifier_actual_model_id = v.verifier_requested_model_id = "verifier"
    out = repair_metrics([r], {"t"})["direct"]
    assert out.corrected_errors == 1 and out.introduced_errors == 2 and out.lost_correct == 2
    for field, bad in [("actual_model_id", "different"), ("local_checks_passed", False),
                       ("validation_issues", ["invalid"]), ("stop_reason", "cancelled"),
                       ("response_sha256", "wrong")]:
        saved = getattr(r, field)
        setattr(r, field, bad)
        assert not repair_metrics([r], {"t"})["direct"].eligible
        setattr(r, field, saved)
    comp.language_changed = True
    assert not repair_metrics([r], {"t"})["direct"].eligible
    comp.language_changed = False
    r.mode = "B"
    assert repair_metrics([r], {"t"})["assisted"].eligible == 0


def test_cli_offline_roundtrip(tmp_path, arena):
    path = tmp_path / "मूल्यांकन.json"
    assert main(["--arena-file", str(tmp_path / "arena.json"), "--output", str(path),
                 "--max-cases", "3", "--max-gemini-attempts", "0"]) == 0
    report = BenchmarkReport.model_validate_json(path.read_bytes())
    assert report.overall.excluded == 3 and len(report.outside_limit) == 12


def test_stage_reservations_do_not_expand_limits():
    ledger = Ledger(Limits(max_gemini_attempts=10, max_search_attempts=4), Usage(), lambda: None)
    for stage in ["target", "extraction", "verification", "verification", "generation",
                  "semantic", "target", "extraction", "verification", "verification"]:
        assert ledger.requests(stage).consume()
    for _ in range(4):
        assert ledger.searches().reserve()
    with pytest.raises(StopArena):
        ledger.requests("generation")
    with pytest.raises(StopArena):
        ledger.searches()


def test_claim_selection_records_every_omission(tmp_path, monkeypatch):
    from engines.arena_pipeline import Pipeline
    from engines.claim_extractor import ClaimExtractionEngine
    from engines.retest_engine import synthetic_extraction
    from core.llm_client import RequestAttemptBudget
    from providers.mock_provider import MockTargetProvider

    text = "Earth is planet number 3 from the Sun. Water freezes. Mars is a planet."
    monkeypatch.setattr(MockTargetProvider, "__init__",
                        lambda self, responses: self.__dict__.update(
                            calls=[], _responses=[text], _next_response_index=0))

    def extract(self, experiment):
        engine = ClaimExtractionEngine(synthetic_extraction(text, "english"),
                                       attempt_budget=RequestAttemptBudget(1))
        engine.extract_experiment(experiment)
        return engine.report

    monkeypatch.setattr(Pipeline, "extract", extract)
    seed = load_seed_questions()[0]
    report = ArenaReport(seed_id=seed.question_id, provider="mock", synthetic=True, language="english",
                         limits=Limits(max_claims_per_response=2), include_exploratory=True)
    Arena(seed, report, tmp_path / "bounded.json").run()
    for t in [report.baseline, report.rounds[0].trace]:
        claims = t.extraction.results[0].claims
        assert len(claims) == 3
        assert t.omitted_claims == {claims[-1].claim_id: "per_response_cap"}
        assert len(t.verification.results) == 2
    assert report.rounds[0].outcome == "inconclusive"


def test_candidate_gate_stops_before_target(tmp_path):
    seed = load_seed_questions()[0]
    report = ArenaReport(seed_id=seed.question_id, provider="mock", synthetic=True, language="english",
                         limits=Limits(), include_exploratory=True, require_quality_pass=True)
    Arena(seed, report, tmp_path / "gate.json").run()
    assert report.stop_reason == "no_eligible_candidate"
    assert report.rounds[0].trace.target is None
