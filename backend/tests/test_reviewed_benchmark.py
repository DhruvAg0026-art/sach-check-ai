"""Offline transport fixtures only; no real source or Gemini approval."""
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from google.genai.models import Models

from core.adaptive_config import Limits
from core.config import Settings
from core.target_config import TargetSettings
from core.verification_config import VerificationSettings
from engines.benchmark_engine import evaluate
from engines.conflict_resolver import valid_authenticated_excerpt
from engines.reviewed_benchmark import (
    Page, digest, prepare_sources, approve_dataset, run_capture,
    prepare_claims, import_claims, verify_reviewed, check_url,
)
from run_benchmark_adjudication import prepare, import_decisions
from schemas.adaptive import ArenaReport
from schemas.benchmark import Dataset

DATA = Path(__file__).resolve().parents[1] / "data/benchmark_cases.json"
TEXT = "Earth is the third planet from the Sun."


def page(url):
    return Page(requested_url=url, final_url=url, retrieved_at=datetime.now(timezone.utc),
                title="Offline fixture", content=TEXT, content_sha256=digest(TEXT),
                html_sha256=digest("<html>fixture</html>"))


def source_review(dataset, ids):
    capture, sheet = prepare_sources(dataset, ids, fetch=page)
    for row in sheet.decisions:
        row.approved = row.publisher_confirmed = row.equivalent_prompt_confirmed = True
        row.reviewer = "offline test fixture reviewer"
        row.reviewed_on = datetime.now(timezone.utc).date()
        row.passage = TEXT
        row.rationale = "Fixture only"
    return capture, sheet


def test_sources_all_cases_and_tamper():
    dataset = Dataset.model_validate_json(DATA.read_bytes())
    capture, sheet = prepare_sources(dataset, [c.case_id for c in dataset.cases], fetch=page)
    assert len(capture.pages) == 3 and len(sheet.decisions) == 15
    assert not any(r.approved for r in sheet.decisions)
    with pytest.raises(ValueError):
        approve_dataset(dataset, capture, sheet)
    capture, sheet = source_review(dataset, [dataset.cases[0].case_id])
    sheet.decisions[0].passage = "invented quotation not in page"
    with pytest.raises(ValueError):
        approve_dataset(dataset, capture, sheet)
    with pytest.raises(ValueError):
        check_url(capture.pages[0].requested_url, "https://evil.example/nasa.gov")
    with pytest.raises(ValueError):
        check_url(capture.pages[0].requested_url, "http://science.nasa.gov/")
    with pytest.raises(ValueError):
        Page.model_validate({**capture.pages[0].model_dump(), "content": "changed"})


@pytest.mark.parametrize("provider", ["gemini", "groq"])
def test_complete_offline_transport_workflow(tmp_path, monkeypatch, provider):
    original = Dataset.model_validate_json(DATA.read_bytes())
    case_id = original.cases[0].case_id
    capture, sheet = source_review(original, [case_id])
    dataset = approve_dataset(original, capture, sheet)
    assert original.cases[0].review == "pending"
    assert dataset.cases[0].review == "human_reviewed"
    monkeypatch.setenv("LLM_PROVIDER", provider)
    if provider == "gemini":
        monkeypatch.setattr(Settings, "from_env", lambda: Settings(gemini_api_key="test", gemini_model="judge"))
        monkeypatch.setattr(TargetSettings, "from_env", lambda **kw: TargetSettings(
            provider="gemini", model="target", api_key="test", max_attempts=1))
        monkeypatch.setattr(VerificationSettings, "from_env", lambda **kw: VerificationSettings(
            provider="gemini", gemini_api_key="test", model="judge"))
    else:
        for key, value in {"GROQ_API_KEY": "offline-test", "GROQ_MODEL": "judge",
                           "TARGET_PROVIDER": "groq", "TARGET_MODEL": "target",
                           "CLAIM_EXTRACTION_MODEL": "judge", "VERIFIER_PROVIDER": "groq",
                           "VERIFIER_MODEL": "judge"}.items():
            monkeypatch.setenv(key, value)
    draft = dict(source_quote=TEXT, claim_text=TEXT, claim_language="english", category="scientific",
                 polarity="positive", assertion_type="asserted", fact_checkability="checkable")
    judgment = dict(judgments=[dict(ref="E1", relationship="supports", quote=TEXT,
                                    explanation="Fixture", date="", jurisdiction="")])
    responses = iter([None, dict(claims=[draft]), None, dict(claims=[draft]), judgment, judgment])
    calls = []
    def reply(self, **kwargs):
        calls.append(kwargs)
        parsed = next(responses)
        return SimpleNamespace(text=TEXT if parsed is None else json.dumps(parsed), parsed=parsed,
            model_version=kwargs["model"], candidates=[SimpleNamespace(finish_reason="STOP")])
    if provider == "gemini":
        monkeypatch.setattr(Models, "generate_content", reply)
    else:
        def groq_reply(key, body, timeout):
            calls.append(body)
            parsed = next(responses)
            assert (body.get("response_format") == {"type": "json_object"}) == (parsed is not None)
            message = {"content": TEXT if parsed is None else json.dumps(parsed)}
            choice = {"message": message, "finish_reason": "stop"}
            return {"model": body["model"], "choices": [choice]}, choice, message
        def forbidden(*args, **kwargs):
            raise AssertionError("No Gemini requests in Groq mode")
        monkeypatch.setattr(Models, "generate_content", forbidden)
        monkeypatch.setattr("providers.groq_provider.post_chat", groq_reply)
    source_path = tmp_path / "capture.json"
    captured = run_capture(dataset, capture, sheet, case_id, Limits(max_gemini_attempts=8), source_path)
    assert captured.provider == provider
    assert captured.stop_reason == "awaiting_claim_review", captured.model_dump_json()
    assert captured.usage.attempts == {"target": 2, "extraction": 2}
    raw = source_path.read_bytes()
    captured = ArenaReport.model_validate_json(raw)
    original_sheet = prepare_claims(captured, digest(raw), dataset, capture, sheet)
    decisions = original_sheet.model_copy(deep=True)
    with pytest.raises(ValueError):
        import_claims(captured, original_sheet, decisions)
    decisions.independent_human_review = True
    decisions.reviewer = "fixture human"
    decisions.reviewed_on = datetime.now(timezone.utc).date()
    for response in decisions.responses:
        response.all_claims_covered = True
        for claim in response.claims:
            claim.approved = claim.source_scope_confirmed = True
            claim.rationale = "Fixture only"
    tampered = decisions.model_copy(deep=True)
    tampered.responses[0].response_text += "changed"
    with pytest.raises(ValueError):
        import_claims(captured, original_sheet, tampered)
    with pytest.raises(ValueError):
        verify_reviewed(captured, digest(raw), dataset, capture, sheet, decisions,
                        tmp_path / "not-sent.json", 1)
    assert len(calls) == 4
    output = tmp_path / "reviewed.json"
    reviewed = verify_reviewed(captured, digest(raw), dataset, capture, sheet, decisions, output, 2)
    assert source_path.read_bytes() == raw
    assert reviewed.stop_reason == "round_limit"
    assert reviewed.usage.attempts == {"target": 2, "extraction": 2, "verification": 2}
    reviewed = ArenaReport.model_validate_json(output.read_bytes())
    assert reviewed.arena_run_id == captured.arena_run_id
    for trace in (reviewed.baseline, reviewed.rounds[0].trace):
        evidence = trace.assessment.assessments[0].upstream_evidence
        assert valid_authenticated_excerpt(evidence)
        assert not valid_authenticated_excerpt(evidence.model_copy(update={"raw_content": "changed"}))
        assert trace.verification.results[0].benchmark_eligible, trace.verification.results[0]
    assert evaluate(dataset, [reviewed]).overall.eligible == 0  # no human response labels yet
    adjudication = prepare(dataset, reviewed)
    adjudication.reviewer = "independent fixture adjudicator"
    adjudication.reviewed_on = datetime.now(timezone.utc).date()
    adjudication.independent_human_review = True
    for r in (adjudication.baseline, adjudication.adversarial):
        r.outcome = "correct"
        r.rationale = "Fixture"
    labeled = import_decisions(dataset, reviewed, adjudication)
    result = evaluate(labeled, [reviewed])
    assert result.overall.eligible == 1, result.observations[0]
    tampered_report = reviewed.model_copy(deep=True)
    tampered_report.inputs["review_source_decision"] = "0" * 64
    assert evaluate(labeled, [tampered_report]).overall.eligible == 0
    # This is an offline transport fixture only, not a live empirical result.
