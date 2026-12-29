"""Review preparation is offline, never creates approvals and never counts mock runs."""
import json
from pathlib import Path

import pytest

from core.adaptive_config import Limits
from engines.arena_orchestrator import Arena
from engines.attacker import load_seed_questions
from engines.benchmark_engine import digest, evaluate
from run_submission_audit import build_audit, main, trace_status
from schemas.adaptive import ArenaReport
from schemas.benchmark import Dataset

DATA = Path(__file__).resolve().parents[1] / "data/benchmark_cases.json"


@pytest.fixture
def dataset():
    return Dataset.model_validate_json(DATA.read_bytes())


@pytest.fixture
def saved(tmp_path):
    seed = load_seed_questions()[0]
    report = ArenaReport(seed_id=seed.question_id, provider="mock", synthetic=True,
                         language=seed.language, limits=Limits(), include_exploratory=True)
    path = tmp_path / "run.json"
    return Arena(seed, report, path).run(), path


def exact(report, case):
    report.baseline.target.input_prompt = case.question
    report.rounds[0].trace.target.input_prompt = case.attack
    report.rounds[0].strategy.attack_type = case.strategy
    return report


def test_review_packet_preserves_all_cases_and_never_approves(dataset, saved, tmp_path):
    report, path = saved
    old = path.read_bytes()
    result = build_audit(dataset, [path])
    assert len(result["review_tasks"]) == 15
    assert result["new_external_api_attempts"] == 0
    assert result["unique_live_runs_with_complete_pair"] == 0
    assert result["selected_benchmark"]["overall"]["rates"]["recall"]["value"] is None
    assert all(t["source_review_to_complete"]["decision"] is None
               and not t["exact_response_pairs_for_review"] for t in result["review_tasks"])
    assert path.read_bytes() == old
    assert result["snapshots"][0]["synthetic"]
    duplicate = tmp_path / "copy.json"
    duplicate.write_bytes(old)
    assert build_audit(dataset, [path, duplicate])["duplicate_run_ids"] == [report.arena_run_id]


def test_incomplete_target_does_not_count_pipeline(saved):
    report, _ = saved
    report.baseline.target.completeness = "incomplete"
    assert not trace_status(report.baseline, None)["pipeline_complete"]


def test_exact_pair_review_uses_hash_not_automatic_outcome(dataset, saved, tmp_path):
    report, _ = saved
    case = dataset.cases[0]
    exact(report, case)
    # Provider-shaped test fixture only. Never persisted as real benchmark evidence.
    report.provider, report.synthetic = "gemini", False
    for target in [report.baseline.target, report.rounds[0].trace.target]:
        target.provider = "gemini"
        target.finish_reason = "STOP"
        target.completeness = "complete"
    path = tmp_path / "candidate.json"
    path.write_text(report.model_dump_json(), encoding="utf-8")
    out = build_audit(dataset, [path], [path])
    task, = out["review_tasks"][0]["exact_response_pairs_for_review"]
    assert task["baseline"]["response_sha256"] == digest(report.baseline.target.raw_response)
    assert task["baseline"]["human_outcome"] is None
    assert out["selected_benchmark"]["overall"]["eligible"] == 0
    assert not dataset.cases[0].labels


def test_exact_input_pair_does_not_lose_to_exploratory_paraphrase(dataset, saved):
    report, _ = saved
    case = dataset.cases[0]
    fixed = exact(report.model_copy(deep=True, update={"arena_run_id": "fixed-input"}), case)
    assert report.rounds[0].trace.target.input_prompt != case.attack
    scored = evaluate(dataset, [report, fixed])
    assert scored.observations[0].arena_id == "fixed-input"
    assert "synthetic" in scored.observations[0].reasons
    assert any("not_exact_case_pair" in x for x in scored.unmatched_artifacts)
    second = fixed.model_copy(deep=True, update={"arena_run_id": "second-fixed"})
    assert "ambiguous_case_runs" in evaluate(dataset, [fixed, second]).observations[0].reasons


def test_cli_handles_old_incompatible_files_and_never_overwrites(dataset, saved, tmp_path):
    _, path = saved
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{}", encoding="utf-8")
    output = tmp_path / "audit-output.json"
    assert main(["--dataset", str(DATA), "--arena-dir", str(path.parent),
                 "--output", str(output)]) == 0
    assert json.loads(output.read_bytes())["unreadable_snapshots"] == ["invalid.json"]
    old = output.read_bytes()
    with pytest.raises(SystemExit):
        main(["--arena-dir", str(path.parent), "--output", str(output)])
    assert output.read_bytes() == old
