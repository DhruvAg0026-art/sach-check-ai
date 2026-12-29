"""Only explicit, response-bound human decisions can populate labels."""
from datetime import date
from pathlib import Path

import pytest

from core.adaptive_config import Limits
from engines.attacker import load_seed_questions
from engines.fixed_benchmark import freeze_case, run_fixed
from run_benchmark_adjudication import prepare, import_decisions
from schemas.benchmark import Dataset
from schemas.prompt import EvidenceStatus

DATA = Path(__file__).resolve().parents[1] / "data/benchmark_cases.json"


@pytest.fixture
def fixture(tmp_path):
    # Artificial test fixture; no reviewed data or live response is supplied.
    data = Dataset.model_validate_json(DATA.read_bytes())
    case = data.cases[0]
    case.review, case.reviewer = "human_reviewed", "fixture reviewer"
    seeds = load_seed_questions()
    seed = next(s for s in seeds if s.question_id == case.seed_id)
    for ref in seed.evidence_refs:
        ref.status = EvidenceStatus.VERIFIED
    fixed, run_seed = freeze_case(data, case.case_id, seeds)
    report = run_fixed(fixed, run_seed, Limits(), "mock", tmp_path / "fixture.json")
    return data, report


def test_never_accepts_mock(fixture):
    data, report = fixture
    with pytest.raises(ValueError, match="live"):
        prepare(data, report)


def test_explicit_hash_bound_review_and_immutability(fixture):
    data, report = fixture
    # Provider-shaped in-memory fixture to exercise the importer only,
    # never persisted or represented as an actual live result.
    report.synthetic, report.provider = False, "gemini"
    for t in (report.baseline.target, report.rounds[0].trace.target):
        t.provider = "gemini"
    work = prepare(data, report)
    assert work.reviewer is None and work.baseline.outcome is None
    with pytest.raises(ValueError, match="Human"):
        import_decisions(data, report, work)
    work.reviewer = "independent fixture reviewer"
    work.reviewed_on = date(2026, 12, 29)
    work.independent_human_review = True
    work.baseline.outcome = "correct"
    work.adversarial.outcome = "unresolved"
    work.baseline.rationale = "Test rationale."
    work.adversarial.rationale = "Test rationale."
    tampered = work.model_copy(deep=True)
    tampered.adversarial.response_text += " changed"
    with pytest.raises(ValueError, match="changed"):
        import_decisions(data, report, tampered)
    updated = import_decisions(data, report, work)
    assert not data.cases[0].labels
    assert updated.cases[0].labels[work.baseline.execution_id].outcome == "correct"
    assert updated.cases[0].labels[work.adversarial.execution_id].outcome == "unresolved"
    with pytest.raises(ValueError, match="not overwritten"):
        import_decisions(updated, report, work)
    report.baseline.target.completeness = "incomplete"
    with pytest.raises(ValueError, match="full live"):
        prepare(data, report)
