from __future__ import annotations

import json
from pathlib import Path

from run_evidence_retrieval import main


def test_evidence_cli_mock_selection_and_utf8_persistence(
    tmp_path: Path,
    monkeypatch,
) -> None:
    claims_path = tmp_path / "claims.json"
    claims_path.write_text(
        json.dumps(
            [
                {"claim_id": "claim-hindi", "claim_text": "पृथ्वी तीसरा ग्रह है।"},
                {"claim_id": "claim-english", "claim_text": "Earth orbits the Sun."},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    output_path = tmp_path / "evidence.json"
    monkeypatch.setenv("SEARCH_MAX_ATTEMPTS", "1")
    monkeypatch.setenv("SEARCH_MAX_QUERIES_PER_CLAIM", "2")

    exit_code = main(
        [
            "--claims-file",
            str(claims_path),
            "--claim-id",
            "claim-hindi",
            "--provider",
            "mock",
            "--max-api-attempts",
            "2",
            "--max-queries-per-claim",
            "2",
            "--include-exploratory",
            "--output",
            str(output_path),
        ]
    )

    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert exit_code == 0
    assert len(payload["results"]) == 1
    assert payload["results"][0]["claim_id"] == "claim-hindi"
    assert payload["results"][0]["grounding_status"] == "ungrounded"
    assert payload["results"][0]["retrieval_mode"] == "exploratory"
    assert payload["results"][0]["status"] == "no_results"
    assert "पृथ्वी" in output_path.read_text(encoding="utf-8")
