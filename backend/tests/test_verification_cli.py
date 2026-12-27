from __future__ import annotations

import json
from pathlib import Path

from run_verification import main
from schemas.claim import (
    ClaimExtractionModelConfiguration,
    ClaimExtractionReport,
    ClaimExtractionResult,
    ClaimExtractionStatus,
)
from test_verifier import make_pipeline


def test_cli_runs_saved_module3_to_module5_chain_offline(
    tmp_path: Path,
) -> None:
    item, evidence_report, source_report = make_pipeline()
    claim = item.extracted_claim
    assert claim is not None
    module3 = ClaimExtractionReport(
        model_configuration=ClaimExtractionModelConfiguration(
            provider="mock",
            requested_model_id="extract-model",
            request_timeout_seconds=2,
            total_timeout_seconds=4,
            max_attempts_per_input=1,
        ),
        api_attempt_budget=0,
        api_attempts_used=0,
        api_attempts_remaining=0,
        results=[
            ClaimExtractionResult(
                source_provenance=item.source_provenance,
                source_text=item.source_text,
                question_context="Question is context only.",
                status=ClaimExtractionStatus.SUCCESS,
                claims=[claim],
                extraction_model=claim.extraction_model,
            )
        ],
    )
    claims_path = tmp_path / "module3.json"
    evidence_path = tmp_path / "module4.json"
    assessment_path = tmp_path / "module5.json"
    output_path = tmp_path / "module6.json"
    module3_json = json.dumps(module3.model_dump(mode="json"), ensure_ascii=False)
    evidence_json = json.dumps(
        evidence_report.model_dump(mode="json"),
        ensure_ascii=False,
    )
    assessment_json = json.dumps(
        source_report.model_dump(mode="json"),
        ensure_ascii=False,
    )
    claims_path.write_text(module3_json, encoding="utf-8")
    evidence_path.write_text(evidence_json, encoding="utf-8")
    assessment_path.write_text(assessment_json, encoding="utf-8")

    exit_code = main(
        [
            "--claims-file",
            str(claims_path),
            "--evidence-file",
            str(evidence_path),
            "--assessment-file",
            str(assessment_path),
            "--provider",
            "mock",
            "--include-exploratory",
            "--max-api-attempts",
            "2",
            "--output",
            str(output_path),
        ]
    )

    saved = json.loads(output_path.read_text(encoding="utf-8"))
    assert exit_code == 0
    assert len(saved["results"]) == 1
    assert saved["results"][0]["factual_verdict"] == "not_verified"
    assert saved["api_attempts_used"] == 0
    assert saved["search_api_calls_made"] == 0
    assert claims_path.read_text(encoding="utf-8") == module3_json
    assert evidence_path.read_text(encoding="utf-8") == evidence_json
    assert assessment_path.read_text(encoding="utf-8") == assessment_json


def test_cli_attaches_local_document_and_writes_separate_assessment(
    tmp_path: Path,
) -> None:
    item, evidence_report, source_report = make_pipeline()
    claim = item.extracted_claim
    assert claim is not None
    module3 = ClaimExtractionReport(
        model_configuration=ClaimExtractionModelConfiguration(
            provider="mock",
            requested_model_id="extract-model",
            request_timeout_seconds=2,
            total_timeout_seconds=4,
            max_attempts_per_input=1,
        ),
        api_attempt_budget=0,
        results=[
            ClaimExtractionResult(
                source_provenance=item.source_provenance,
                source_text=item.source_text,
                question_context=None,
                status=ClaimExtractionStatus.SUCCESS,
                claims=[claim],
                extraction_model=claim.extraction_model,
            )
        ],
    )
    claims_path = tmp_path / "module3.json"
    evidence_path = tmp_path / "module4.json"
    assessment_path = tmp_path / "module5.json"
    content_path = tmp_path / "local-content.json"
    output_path = tmp_path / "module6.json"
    enriched_path = tmp_path / "module5-enriched.json"
    claims_path.write_text(
        json.dumps(module3.model_dump(mode="json"), ensure_ascii=False),
        encoding="utf-8",
    )
    evidence_path.write_text(
        json.dumps(evidence_report.model_dump(mode="json"), ensure_ascii=False),
        encoding="utf-8",
    )
    assessment_path.write_text(
        json.dumps(source_report.model_dump(mode="json"), ensure_ascii=False),
        encoding="utf-8",
    )
    evidence_id = source_report.assessments[0].evidence_id
    content_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "documents": [
                    {
                        "evidence_id": evidence_id,
                        "document_id": "local-page-copy",
                        "content": "Earth is the third planet from the Sun.",
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    exit_code = main(
        [
            "--claims-file",
            str(claims_path),
            "--evidence-file",
            str(evidence_path),
            "--assessment-file",
            str(assessment_path),
            "--provider",
            "mock",
            "--include-exploratory",
            "--source-content-file",
            str(content_path),
            "--enriched-assessment-output",
            str(enriched_path),
            "--output",
            str(output_path),
        ]
    )

    enriched = json.loads(enriched_path.read_text(encoding="utf-8"))
    assert exit_code == 0
    assert enriched["assessments"][0]["upstream_evidence"]["source_content_origin"] == "local_document"
    assert enriched["llm_api_calls_made"] == 0
    assert output_path.exists()
    assert assessment_path.read_text(encoding="utf-8") != enriched_path.read_text(encoding="utf-8")
