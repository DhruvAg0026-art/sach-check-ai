"""Offline tests for local benchmark review discovery and persistence."""
import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.benchmark_review import (
    AnswerSave,
    BenchmarkReviewStore,
    ClaimSave,
    WorksheetGeneration,
)
from core.api_config import ApiConfig
from main import create_app
from run_benchmark_adjudication import ResponseDecision, Worksheet
from engines.reviewed_benchmark import ClaimDecision
from schemas.benchmark import Dataset
from pathlib import Path


def test_empty_review_storage_discovers_all_frozen_cases(tmp_path):
    store = BenchmarkReviewStore(tmp_path)
    dashboard = store.dashboard()
    assert len(dashboard.cases) == 15
    assert {item.language for item in dashboard.cases} == {"english", "hindi", "hinglish"}
    assert all(item.capture_status == "missing" for item in dashboard.cases)
    metrics = store.metrics()
    assert metrics.coverage["cases"] == 15
    assert metrics.coverage["capture_coverage"]["value"] == 0
    assert metrics.target_model_factual_accuracy["baseline_accuracy"]["value"] is None
    store.close()


def test_save_is_atomic_backed_up_and_optimistically_locked(tmp_path):
    store = BenchmarkReviewStore(tmp_path)
    destination = tmp_path / "generated_submission" / "answer.json"
    original = WorksheetGeneration(answer_worksheets=1, claim_worksheets=0,
                                   already_present=0, unavailable=0)
    first_hash = store._persist(destination, original, None)
    assert json.loads(destination.read_text(encoding="utf-8"))["answer_worksheets"] == 1
    updated = original.model_copy(update={"answer_worksheets": 2})
    second_hash = store._persist(destination, updated, first_hash)
    assert second_hash != first_hash
    backups = list(destination.parent.glob("answer.json.*.bak"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text(encoding="utf-8"))["answer_worksheets"] == 1
    with pytest.raises(HTTPException) as conflict:
        store._persist(destination, original, first_hash)
    assert conflict.value.status_code == 409
    assert json.loads(destination.read_text(encoding="utf-8"))["answer_worksheets"] == 2
    store.close()


def test_review_contracts_reject_bad_hashes_and_keep_evidence_selection():
    response = ResponseDecision(
        execution_id="run-baseline", input_prompt="question", response_text="answer",
        response_sha256="a" * 64)
    worksheet = Worksheet(
        case_id="case", case_sha256="b" * 64, arena_run_id="run",
        baseline=response, adversarial=response.model_copy(update={"execution_id": "run-attack"}))
    with pytest.raises(ValidationError):
        AnswerSave.model_validate({"expected_file_sha256": "not-a-hash", "worksheet": worksheet})
    with pytest.raises(ValidationError):
        ClaimSave.model_validate({"unexpected": True, "worksheet": {}})
    claim = ClaimDecision.model_validate({"claim": {
        "claim_id": "claim", "execution_id": "run-baseline", "source_quote": "quote",
        "claim_text": "text", "source_span_status": "exact", "source_span_valid": True,
        "claim_language": "english", "category": "other", "polarity": "positive",
        "assertion_type": "asserted", "fact_checkability": "checkable",
        "extraction_model": {
            "provider": "groq", "requested_model_id": "model", "request_latency_seconds": 0,
            "api_attempt_count": 1,
        },
    }, "evidence_ids": ["source-page-hash"]})
    assert claim.evidence_ids == ["source-page-hash"]


def test_api_serves_local_dashboard_and_never_starts_unconfirmed_live_work(tmp_path):
    with TestClient(create_app(ApiConfig(enable_live=False), tmp_path)) as client:
        response = client.get("/api/v1/benchmark-review/cases")
        assert response.status_code == 200
        assert len(response.json()["cases"]) == 15
        assert response.json()["live_enabled"] is False
        assert set(response.json()["live_target_configuration"]) <= {
            "provider", "target_model_id", "extraction_model_id", "max_output_tokens",
        }
        assert client.get("/api/v1/benchmark-review/metrics").status_code == 200
        exported = client.get("/api/v1/benchmark-review/export.json")
        assert len(exported.json()["dashboard"]["cases"]) == 15
        csv_export = client.get("/api/v1/benchmark-review/export.csv").json()["csv"]
        assert csv_export.splitlines()[0].endswith("target_configuration_json,capture_sha256")
        assert len(csv_export.splitlines()) == 16
        preflight = client.options(
            "/api/v1/benchmark-review/cases/example/answer",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "PUT",
                "Access-Control-Request-Headers": "content-type",
            })
        assert preflight.status_code == 200
        assert "PUT" in preflight.headers["access-control-allow-methods"]
        no_confirmation = client.post("/api/v1/benchmark-review/run", json={
            "action": "pending", "confirm_live": False,
            "max_attempts_per_case": 12, "max_seconds_per_case": 300,
        })
        assert no_confirmation.status_code == 422
        disabled = client.post("/api/v1/benchmark-review/run", json={
            "action": "pending", "confirm_live": True,
            "max_attempts_per_case": 12, "max_seconds_per_case": 300,
        })
        assert disabled.status_code == 403
