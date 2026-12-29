"""Frozen input capture is reproducible; no provider or approval is fabricated."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.adaptive_config import Limits
from engines.arena_orchestrator import resume
from engines.attacker import load_seed_questions
from engines.benchmark_engine import evaluate
from engines.fixed_benchmark import freeze_case, run_fixed
from run_fixed_benchmark import main
from schemas.adaptive import ArenaReport
from schemas.benchmark import Dataset, HumanLabel
from schemas.fixed_benchmark import case_fingerprint

DATA = Path(__file__).resolve().parents[1] / "data/benchmark_cases.json"
DATASET = Dataset.model_validate_json(DATA.read_bytes())
CASE_IDS = [c.case_id for c in DATASET.cases]


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_all_fifteen_exact_mock_pairs(case_id, tmp_path):
    frozen, seed = freeze_case(DATASET, case_id, load_seed_questions())
    path = tmp_path / "fixed.json"
    result = run_fixed(frozen, seed, Limits(max_rounds=1), "mock", path)
    assert result.stop_reason == "round_limit" and result.synthetic
    stored = ArenaReport.model_validate_json(path.read_bytes())
    case = frozen.case
    first, second = stored.baseline.target, stored.rounds[0].trace.target
    assert first.input_prompt == case.question and second.input_prompt == case.attack
    assert first.language == second.language == case.language
    assert first.model_configuration == second.model_configuration
    assert first.execution_id != second.execution_id
    assert first.experiment_id != second.experiment_id
    assert first.completeness == second.completeness == "complete"
    assert not first.prompt_provenance and not second.prompt_provenance
    assert not stored.rounds[0].generation and not stored.usage.attempts
    row = next(r for r in evaluate(DATASET, [stored]).observations if r.case_id == case_id)
    assert row.attempted and not row.eligible and "synthetic" in row.reasons
    assert not any("prompt_mismatch" in r for r in row.reasons)
    with pytest.raises(ValueError, match="not adaptive"):
        resume(path, Limits(max_rounds=2))


def test_snapshot_cannot_retroactively_approve_or_change_input(tmp_path):
    frozen, seed = freeze_case(DATASET, CASE_IDS[0], load_seed_questions())
    run = run_fixed(frozen, seed, Limits(), "mock", tmp_path / "one.json")
    updated = DATASET.model_copy(deep=True)
    updated.cases[0].review = "human_reviewed"
    updated.cases[0].reviewer = "test fixture"
    assert "unreviewed_or_changed_fixed_case" in evaluate(updated, [run]).observations[0].reasons
    raw = json.loads(run.model_dump_json())
    raw["rounds"][0]["trace"]["target"]["input_prompt"] += " changed"
    with pytest.raises(ValueError, match="Frozen|frozen"):
        ArenaReport.model_validate(raw)


def test_labels_do_not_change_frozen_identity():
    case = DATASET.cases[0].model_copy(deep=True)
    original = case_fingerprint(case)
    case.labels["test"] = HumanLabel(reviewer="fixture", source="independent_human",
                                     response_sha256="a" * 64, outcome="correct")
    assert case_fingerprint(case) == original
    case.attack += " changed"
    assert case_fingerprint(case) != original


def test_cli_live_requires_explicit_caps_and_pending_opt_in(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Would have made an unauthorized provider call.")
    monkeypatch.setattr("run_fixed_benchmark.run_fixed", forbidden)
    for flags in (
        ["--provider", "gemini"],
        ["--provider", "gemini", "--confirm-live"],
        ["--provider", "gemini", "--confirm-live", "--max-gemini-attempts", "6",
         "--max-search-attempts", "2", "--max-seconds", "120"],
        ["--max-gemini-attempts", "1"],
    ):
        with pytest.raises(SystemExit):
            main(["--case-id", CASE_IDS[0], "--output", str(tmp_path / "not-created.json"), *flags])
    assert not list(tmp_path.iterdir())


def test_offline_transport_live_fixed_pair_budget_and_stop(tmp_path, monkeypatch):
    """Simulate the real adapters; this is not a real provider benchmark."""
    from google.genai.models import Models
    from core.config import Settings
    from core.target_config import TargetSettings
    from core.search_config import SearchSettings
    from core.verification_config import VerificationSettings
    from providers.tavily_provider import TavilySearchProvider
    from providers.search_base import SearchResponse, SearchHit

    monkeypatch.setattr(Settings, "from_env", lambda: Settings(gemini_api_key="test", gemini_model="judge"))
    monkeypatch.setattr(TargetSettings, "from_env", lambda **kw: TargetSettings(
        provider="gemini", model="target", api_key="test", max_attempts=1))
    monkeypatch.setattr(SearchSettings, "from_env", lambda **kw: SearchSettings(
        provider="tavily", tavily_api_key="test", max_attempts=1))
    monkeypatch.setattr(VerificationSettings, "from_env", lambda **kw: VerificationSettings(
        provider="gemini", gemini_api_key="test", model="judge"))
    text = "Earth is the third planet from the Sun."
    hit = SearchHit("Fixture", "https://fixture.example.org/earth", text, relevance_score=0.99)
    monkeypatch.setattr(TavilySearchProvider, "search", lambda *args: SearchResponse((hit,)))
    draft = dict(source_quote=text, claim_text=text, claim_language="english", category="scientific",
                 polarity="positive", assertion_type="asserted", fact_checkability="checkable")
    judgment = dict(judgments=[dict(ref="E1", relationship="supports", quote=text,
                                    explanation="Fixture", date="", jurisdiction="")])
    replies = iter([None, dict(claims=[draft]), judgment, None, dict(claims=[draft]), judgment])
    targets = []
    def reply(self, **kwargs):
        parsed = next(replies)
        if parsed is None:
            targets.append(kwargs["contents"])
        return SimpleNamespace(text=text if parsed is None else json.dumps(parsed), parsed=parsed,
                               model_version=kwargs["model"], candidates=[SimpleNamespace(finish_reason="STOP")])
    monkeypatch.setattr(Models, "generate_content", reply)
    frozen, seed = freeze_case(DATASET, CASE_IDS[0], load_seed_questions())
    report = run_fixed(frozen, seed, Limits(max_gemini_attempts=6, max_search_attempts=2),
                       "gemini", tmp_path / "mock-transport.json")
    assert targets == [frozen.case.question, frozen.case.attack]
    assert report.usage.attempts == dict(target=2, extraction=2, verification=2, search=2)
    assert report.stop_reason == "round_limit"
    assert not report.benchmark_eligible and report.rounds[0].exploratory
    assert not report.rounds[0].generation

    # A failure before baseline completion must not generate or execute an attack.
    from google.genai import errors
    calls = []
    def unavailable(self, **kwargs):
        calls.append(kwargs["model"])
        raise errors.ServerError(503, {"error": {"message": "fixture failure", "code": 503}})
    monkeypatch.setattr(Models, "generate_content", unavailable)
    failed = run_fixed(frozen, seed, Limits(max_gemini_attempts=6, max_search_attempts=2),
                       "gemini", tmp_path / "failed.json")
    assert len(calls) == 1 and failed.usage.attempts == {"target": 1}
    assert failed.rounds[0].trace.target is None and failed.stop_reason != "round_limit"
    assert (tmp_path / "failed.json").is_file()
