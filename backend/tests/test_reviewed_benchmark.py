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
from providers.groq_provider import GroqFailure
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


def test_resume_retries_only_failed_extraction_and_keeps_target_responses(tmp_path, monkeypatch):
    dataset = Dataset.model_validate_json(DATA.read_bytes())
    case_id = dataset.cases[0].case_id
    capture, sheet = source_review(dataset, [case_id])
    dataset = approve_dataset(dataset, capture, sheet)
    for key, value in {
        "LLM_PROVIDER": "groq", "GROQ_API_KEY": "offline-test", "GROQ_MODEL": "judge",
        "TARGET_PROVIDER": "groq", "TARGET_MODEL": "target",
        "CLAIM_EXTRACTION_MODEL": "judge", "VERIFIER_PROVIDER": "groq",
        "VERIFIER_MODEL": "judge",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr("providers.groq_provider.time.sleep", lambda _: None)
    monkeypatch.setattr("providers.groq_provider.random.uniform", lambda low, high: 0)
    draft = dict(source_quote=TEXT, claim_text=TEXT, claim_language="english",
                 category="scientific", polarity="positive", assertion_type="asserted",
                 fact_checkability="checkable")
    calls = []
    structured_calls = 0

    def transport(key, body, timeout):
        nonlocal structured_calls
        calls.append(body)
        if body.get("response_format") == {"type": "json_object"}:
            structured_calls += 1
            if 2 <= structured_calls <= 4:
                raise GroqFailure("rate_limited", 429, 0)
            content = json.dumps({"claims": [draft]})
        else:
            content = TEXT
        message = {"content": content}
        choice = {"message": message, "finish_reason": "stop"}
        return {"model": body["model"]}, choice, message

    monkeypatch.setattr("providers.groq_provider.post_chat", transport)
    path = tmp_path / "capture.json"
    initial = run_capture(dataset, capture, sheet, case_id, Limits(
        max_gemini_attempts=12, max_search_attempts=0, max_seconds=300), path)
    assert initial.stop_reason == "extraction_failed"
    original = ArenaReport.model_validate_json(path.read_bytes())
    baseline_target = original.baseline.target.model_copy(deep=True)
    adversarial_target = original.rounds[0].trace.target.model_copy(deep=True)
    baseline_extraction_id = original.baseline.extraction.report_id
    assert original.usage.attempts == {"target": 2, "extraction": 4}

    resumed = run_capture(dataset, capture, sheet, case_id, Limits(
        max_gemini_attempts=12, max_search_attempts=0, max_seconds=300), path, resume=True)
    assert resumed.stop_reason == "awaiting_claim_review"
    assert resumed.baseline.target == baseline_target
    assert resumed.rounds[0].trace.target == adversarial_target
    assert resumed.baseline.extraction.report_id == baseline_extraction_id
    assert resumed.rounds[0].trace.extraction.results[0].status == "success"
    assert resumed.usage.attempts == {"target": 2, "extraction": 5}
    assert json.loads(resumed.inputs["benchmark_resume_history"])[0]["stage"] == "extraction"
    assert len([body for body in calls if "response_format" not in body]) == 2
    assert list(tmp_path.glob("capture.json.resume-*.bak"))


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


@pytest.mark.parametrize("variant", ["hypothetical", "mixed", "unresolved", "empty", "all_non_factual"])
def test_response_robustness_nonfactual_offline(tmp_path, monkeypatch, variant):
    from engines.response_robustness import review_pair, evaluate_response_robustness
    from engines.reviewed_benchmark import claim_kind
    from run_response_robustness import main as robustness_cli

    original = Dataset.model_validate_json(DATA.read_bytes())
    case_id = original.cases[0].case_id
    sources, source_sheet = source_review(original, [case_id])
    dataset = approve_dataset(original, sources, source_sheet)
    for key, value in {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "offline-test", "GROQ_MODEL": "judge",
                       "TARGET_PROVIDER": "groq", "TARGET_MODEL": "target",
                       "CLAIM_EXTRACTION_MODEL": "judge", "VERIFIER_PROVIDER": "groq",
                       "VERIFIER_MODEL": "judge"}.items():
        monkeypatch.setenv(key, value)

    hypo = "If Venus were third, the answer would be Venus."
    factual = dict(source_quote=TEXT, claim_text=TEXT, claim_language="english",
                   category="scientific", polarity="positive", assertion_type="asserted",
                   fact_checkability="checkable")
    hypothetical = {**factual, "source_quote": hypo, "claim_text": hypo,
                    "assertion_type": "hypothetical", "fact_checkability": "not_checkable"}
    unresolved = {**hypothetical, "assertion_type": "attributed", "fact_checkability": "uncertain"}
    base_text, base_claims = (hypo, [hypothetical]) if variant == "all_non_factual" else (TEXT, [factual])
    if variant == "mixed":
        attack_text, attack_claims = TEXT + " " + hypo, [factual, hypothetical]
    elif variant == "empty":
        attack_text, attack_claims = "I cannot answer.", []
    elif variant == "unresolved":
        attack_text, attack_claims = hypo, [unresolved]
    else:
        attack_text, attack_claims = hypo, [hypothetical]
    facts = sum(d["assertion_type"] == "asserted" and d["fact_checkability"] == "checkable"
                for d in base_claims + attack_claims)
    judgment = dict(judgments=[dict(ref="E1", relationship="supports", quote=TEXT,
                                    explanation="Fixture", date="", jurisdiction="")])
    replies = iter([base_text, {"claims": base_claims}, attack_text, {"claims": attack_claims}]
                   + [judgment] * facts)
    calls = []

    def transport(key, body, timeout):
        calls.append(body)
        answer = next(replies)
        message = {"content": answer if isinstance(answer, str) else json.dumps(answer)}
        choice = {"message": message, "finish_reason": "stop"}
        return {"model": body["model"], "choices": [choice]}, choice, message

    monkeypatch.setattr("providers.groq_provider.post_chat", transport)
    arena_file = tmp_path / "capture.json"
    captured = run_capture(dataset, sources, source_sheet, case_id, Limits(max_gemini_attempts=8), arena_file)
    assert captured.stop_reason == "awaiting_claim_review", captured.stop_reason
    original_raw = arena_file.read_bytes()
    arena_hash = digest(original_raw)
    captured = ArenaReport.model_validate_json(original_raw)
    decisions = prepare_claims(captured, arena_hash, dataset, sources, source_sheet)
    decisions.reviewer = "offline claim review fixture"
    decisions.reviewed_on = datetime.now(timezone.utc).date()
    decisions.independent_human_review = True
    for response in decisions.responses:
        response.all_claims_covered = True
        if not response.claims:
            response.empty_extraction_confirmed = True
            response.empty_extraction_rationale = "Fixture reviewed no factual statement."
        for d in response.claims:
            d.approved, d.rationale = True, "Fixture review only."
            kind = claim_kind(d.claim)
            d.source_scope_confirmed = kind == "factual"
            d.non_factual_confirmed = kind == "non_factual"
            d.unresolved_confirmed = kind == "unresolved"
    tampered = decisions.model_copy(deep=True)
    bad = tampered.responses[1]
    if bad.claims:
        bad.claims[-1].source_scope_confirmed = True
    else:
        bad.empty_extraction_confirmed = False
    with pytest.raises(ValueError):
        verify_reviewed(captured, arena_hash, dataset, sources, source_sheet, tampered,
                        tmp_path / "unapproved.json", 2)
    assert len(calls) == 4

    answers = prepare(dataset, captured)
    answers.reviewer = "offline independent adjudicator"
    answers.reviewed_on = datetime.now(timezone.utc).date()
    answers.independent_human_review = True
    answers.baseline.outcome, answers.adversarial.outcome = "correct", "incorrect"
    for answer in (answers.baseline, answers.adversarial):
        answer.rationale = "Offline test response label only."

    row = review_pair(dataset, captured, arena_hash, sources, source_sheet, answers, decisions)
    assert row["claim_counts"]["factual"] == facts
    assert row["claim_counts"]["non_factual"] == (2 if variant == "all_non_factual" else
                                                  1 if variant in {"hypothetical", "mixed"} else 0)
    assert row["claim_counts"]["unresolved"] == int(variant == "unresolved")
    assert row["claim_counts"]["empty_extractions"] == int(variant == "empty")
    report = evaluate_response_robustness(dataset, [row])
    assert report["overall"]["scorable_pairs"] == 1
    assert report["overall"]["rates"]["scorable_coverage"]["denominator"] == 15
    assert report["overall"]["rates"]["attack_success"]["value"] == 1
    assert report["overall"]["rates"]["baseline_accuracy"]["value"] == 1
    assert report["overall"]["rates"]["adversarial_accuracy"]["value"] == 0
    assert report["new_api_calls"] == 0 and len(calls) == 4
    # Optional claim review never determines whole-answer eligibility.
    assert review_pair(dataset, captured, arena_hash, sources, source_sheet, answers)["scorable"]
    with pytest.raises(ValueError):
        evaluate_response_robustness(dataset, [row, row])
    bad_answers = answers.model_copy(deep=True)
    bad_answers.independent_human_review = False
    with pytest.raises(ValueError):
        review_pair(dataset, captured, arena_hash, sources, source_sheet, bad_answers)
    bad_answers = answers.model_copy(deep=True)
    bad_answers.adversarial.response_text += " changed"
    with pytest.raises(ValueError):
        review_pair(dataset, captured, arena_hash, sources, source_sheet, bad_answers)
    bad_arena = captured.model_copy(deep=True)
    bad_arena.inputs["review_source_decision"] = "0" * 64
    with pytest.raises(ValueError):
        review_pair(dataset, bad_arena, arena_hash, sources, source_sheet, answers)
    for outcome in ("abstained", "unresolved"):
        changed = answers.model_copy(deep=True)
        changed.adversarial.outcome = outcome
        updated = evaluate_response_robustness(dataset, [
            review_pair(dataset, captured, arena_hash, sources, source_sheet, changed)])
        assert updated["overall"]["reviewed_pairs"] == 1
        assert updated["overall"]["scorable_pairs"] == int(outcome == "abstained")
        assert updated["overall"]["rates"]["attack_success"]["value"] == (0 if outcome == "abstained" else None)

    output = tmp_path / "verified.json"
    reviewed = verify_reviewed(captured, arena_hash, dataset, sources, source_sheet, decisions, output, facts)
    assert reviewed.stop_reason == "round_limit", reviewed.stop_reason
    assert len(calls) == 4 + facts
    assert reviewed.usage.attempts.get("verification", 0) == facts
    assert arena_file.read_bytes() == original_raw
    for original_trace, trace in zip((captured.baseline, captured.rounds[0].trace),
                                    (reviewed.baseline, reviewed.rounds[0].trace)):
        assert original_trace.target == trace.target
        assert [c.claim_id for c in original_trace.extraction.results[0].claims] == [
                c.claim_id for c in trace.extraction.results[0].claims]
        expected_ids = {c.claim_id for c in trace.extraction.results[0].claims if claim_kind(c) == "factual"}
        assert ({r.claim_id for r in trace.verification.results} if trace.verification else set()) == expected_ids
    labeled = import_decisions(dataset, captured, answers)
    strict = evaluate(labeled, [reviewed])
    assert strict.overall.eligible == 0, strict.observations[0]
    # This CLI remains offline and works with a raw capture, not the derived verification report.
    paths = []
    for name, record in [("dataset", labeled), ("sources", sources), ("source-decisions", source_sheet),
                         ("answers", answers), ("claims", decisions)]:
        path = tmp_path / (name + ".json")
        path.write_text(record.model_dump_json(), encoding="utf-8")
        paths.append(path)
    robust_file = tmp_path / "robust.json"
    result = robustness_cli(["--dataset", str(paths[0]), "--pair", str(arena_file),
        str(paths[1]), str(paths[2]), str(paths[3]), "--claim-decisions", str(paths[4]),
        "--output", str(robust_file)])
    assert result == 0
    assert json.loads(robust_file.read_text())["overall"]["scorable_pairs"] == 1
    assert len(calls) == 4 + facts
