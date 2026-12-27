"""Exercise Gemini serialization offline, intercepting the transport only."""
import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from google import genai
from google.genai import errors, types

from core.llm_client import RequestAttemptBudget
from core.verification_config import VerificationSettings
from engines.verifier import EvidenceVerificationEngine
from providers.verification_provider import verification_wire_schema
from providers.verification_registry import create_verification_provider
from providers.search_base import SearchHit
from test_verifier import make_claim_input, make_pipeline


def test_installed_sdk_serializes_flat_required_strings():
    with genai.Client(api_key="offline", vertexai=False) as client:
        with patch.object(client._api_client, "request", side_effect=InterruptedError) as request:
            with pytest.raises(InterruptedError):
                client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents="offline",
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=verification_wire_schema(),
                    ),
                )
    schema = request.call_args.args[2]["generationConfig"]["responseSchema"]
    assert schema["required"] == ["judgments"]
    array = schema["properties"]["judgments"]
    assert set(array) == {"items", "type"}
    row = array["items"]
    assert set(row["required"]) == {
        "ref", "relationship", "quote", "explanation", "date", "jurisdiction"
    }
    assert row["properties"] == {key: {"type": "STRING"} for key in row["required"]}


ROW = dict(ref="E1", relationship="supports", quote="Earth is the third planet from the Sun.",
           explanation="Direct statement.", date="", jurisdiction="")


def run_wire(rows, hits=None, extra_claims=()):
    item, evidence, assessments = make_pipeline(hits=hits, extra_claims=extra_claims)
    client = Mock()
    generate = client.models.generate_content
    if isinstance(rows, Exception):
        generate.side_effect = rows
    else:
        generate.return_value = SimpleNamespace(
            text=json.dumps({"judgments": rows}), model_version="judge",
        )
    settings = VerificationSettings(provider="gemini", model="judge", gemini_api_key="offline")
    budget = RequestAttemptBudget(2)
    provider = create_verification_provider(settings, attempt_budget=budget, client=client)
    engine = EvidenceVerificationEngine(
        provider, settings, attempt_budget=budget, include_exploratory=True,
    )
    report = engine.run([item, *extra_claims], evidence, assessments)
    assert len(report.results) == 1
    assert generate.call_count == budget.attempts_used == report.api_attempts_used == 1
    contents = generate.call_args.kwargs["contents"]
    assert assessments.assessments[0].evidence_id not in contents
    assert json.loads(contents)["evidence"][0]["ref"] == "E1"
    return report.results[0]


@pytest.mark.parametrize("rows", [
    [dict(ROW, relationship="probably")], [dict(ROW, ref="E0")], [ROW, ROW],
    [dict(ROW, explanation="x" * 2001)], [dict(ROW, verdict="verified")],
    [{}], None,
])
def test_invalid_wire_output_fails_closed(rows):
    result = run_wire(rows)
    assert result.provider_error_category
    assert result.factual_verdict == "not_verified"
    assert result.judgments[0].relationship == "insufficient_information"


def test_missing_and_invented_passages():
    missing = run_wire([])
    assert missing.provider_error_category is None
    assert missing.judgments[0].relationship == "insufficient_information"
    invented = run_wire([dict(ROW, quote="Invented passage")])
    assert invented.judgments[0].citation.status == "not_found"
    assert invented.provisional_verdict == "unverifiable"


def test_permanent_error_preserves_diagnostics_and_unused_budget():
    result = run_wire(
        errors.ClientError(400, {"error": {"message": "schema rejected"}}),
        extra_claims=(make_claim_input("Earth is a rocky planet."),),
    )
    assert result.provider_error_category == "permanent_api_error"
    assert result.request_diagnostics[0].http_status_code == 400
    assert not result.request_diagnostics[0].fallback_used


def test_wire_mapping_preserves_grounding_and_conflict():
    other = "Earth is the fourth planet from the Sun."
    hits = tuple(SearchHit(title=host, url=f"https://{host}/earth",
                           snippet=text, relevance_score=score)
                 for host, text, score in [
                     ("science.nasa.gov", ROW["quote"], 0.99), ("esa.int", other, 0.95)
                 ])
    result = run_wire([ROW, dict(ROW, ref="E2", relationship="contradicts", quote=other)], hits)
    assert all(j.citation.status == "grounded" for j in result.judgments)
    assert all(j.citation.source_start_offset == 0 for j in result.judgments)
    assert result.conflicts
    assert result.factual_verdict == "not_verified"
