from __future__ import annotations

import json
from pathlib import Path

from run_source_assessment import main


def make_live_evidence_report() -> dict[str, object]:
    evidence = {
        "schema_version": 1,
        "evidence_id": "evidence-hindi",
        "retrieval_run_id": "run-hindi",
        "claim_id": "claim-hindi",
        "query_id": "query-hindi",
        "query_ids": ["query-hindi"],
        "search_provider": "tavily",
        "original_url": "https://science.nasa.gov/resource/earth",
        "canonical_url": "https://science.nasa.gov/resource/earth",
        "source_hostname": "science.nasa.gov",
        "source_title": "Earth Poster - NASA Science",
        "search_snippet": "पृथ्वी की सतह पर चट्टानें और महासागर हैं।",
        "raw_content": None,
        "source_content_type": "search_snippet",
        "provider_relevance_score": 0.75,
        "publication_date": None,
        "retrieved_at_utc": "2026-12-27T10:00:00Z",
        "query_hits": [
            {
                "query_id": "query-hindi",
                "query": "पृथ्वी की सतह",
                "original_url": "https://science.nasa.gov/resource/earth",
                "title": "Earth Poster - NASA Science",
                "snippet": "पृथ्वी की सतह पर चट्टानें और महासागर हैं।",
                "retrieved_at_utc": "2026-12-27T10:00:00Z",
            }
        ],
        "duplicate_content_group_id": None,
        "assessment_status": "unassessed",
    }
    claim = {
        "claim_id": "claim-hindi",
        "claim_text": "पृथ्वी एक चट्टानी ग्रह है।",
        "claim_language": "hindi",
        "category": "scientific",
        "assertion_type": "asserted",
        "fact_checkability": "checkable",
        "review_status": "needs_review",
        "experimental_candidate": False,
        "factual_verdict": "not_verified",
        "entities": ["पृथ्वी"],
        "numeric_mentions": [],
        "date_mentions": [],
        "applicability_qualifiers": [],
    }
    result = {
        "claim_id": "claim-hindi",
        "extracted_claim": claim,
        "standalone_claim": None,
        "source_provenance": {
            "source_kind": "target_execution",
            "execution_id": "execution-hindi",
            "target_provider": "gemini",
            "target_requested_model_id": "gemini-requested",
            "target_actual_model_id": "gemini-actual",
            "target_model_identity_status": "mismatch",
            "target_strict_model_identity_eligible": False,
            "experimental_candidate": False,
        },
        "extraction_review_status": "needs_review",
        "grounding_status": "grounded",
        "target_model_identity_status": "mismatch",
        "target_strict_model_identity_eligible": False,
        "retrieval_mode": "exploratory",
        "status": "success",
        "evidence": [evidence],
    }
    return {
        "schema_version": 1,
        "report_id": "retrieval-report",
        "retrieval_run_id": "run-hindi",
        "provider_configuration": {"provider": "tavily"},
        "api_attempt_budget": 4,
        "api_attempts_used": 1,
        "api_attempts_remaining": 3,
        "assessment_status": "unassessed",
        "results": [result],
    }


def test_cli_writes_utf8_report_and_preserves_input(tmp_path: Path) -> None:
    evidence_file = tmp_path / "module4.json"
    input_report = make_live_evidence_report()
    input_report["provider_configuration"]["api_key"] = "DUMMY_SEARCH_SECRET"
    input_report["results"][0]["source_provenance"]["api_key"] = "DUMMY_PROVENANCE_SECRET"
    input_report["results"][0]["extracted_claim"]["access_token"] = "DUMMY_CLAIM_SECRET"
    input_report["results"][0]["evidence"][0]["credential"] = "DUMMY_EVIDENCE_SECRET"
    original = json.dumps(input_report, ensure_ascii=False)
    evidence_file.write_text(original, encoding="utf-8")
    output = tmp_path / "module5.json"
    registry_file = (
        Path(__file__).resolve().parents[1] / "data" / "source_registry.json"
    )

    exit_code = main(
        [
            "--evidence-file",
            str(evidence_file),
            "--registry-file",
            str(registry_file),
            "--claim-id",
            "claim-hindi",
            "--output",
            str(output),
        ]
    )

    saved = json.loads(output.read_text(encoding="utf-8"))
    output_text = output.read_text(encoding="utf-8")
    assert exit_code == 0
    assert evidence_file.read_text(encoding="utf-8") == original
    assert "DUMMY_SEARCH_SECRET" not in output_text
    assert "DUMMY_PROVENANCE_SECRET" not in output_text
    assert "DUMMY_CLAIM_SECRET" not in output_text
    assert "DUMMY_EVIDENCE_SECRET" not in output_text
    assert saved["summary"]["assessed_source_count"] == 1
    assessment = saved["assessments"][0]
    assert assessment["upstream_claim"]["claim_text"] == "पृथ्वी एक चट्टानी ग्रह है।"
    assert assessment["target_model_identity_status"] == "mismatch"
    assert assessment["retrieval_mode"] == "exploratory"
    assert assessment["factual_verdict"] == "not_verified"


def test_cli_rejects_unknown_claim_filter_without_creating_output(tmp_path: Path) -> None:
    evidence_file = tmp_path / "module4.json"
    evidence_file.write_text(
        json.dumps(make_live_evidence_report(), ensure_ascii=False),
        encoding="utf-8",
    )
    output = tmp_path / "missing.json"
    registry_file = (
        Path(__file__).resolve().parents[1] / "data" / "source_registry.json"
    )

    exit_code = main(
        [
            "--evidence-file",
            str(evidence_file),
            "--registry-file",
            str(registry_file),
            "--claim-id",
            "missing-claim",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 2
    assert not output.exists()
