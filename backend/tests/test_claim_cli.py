from __future__ import annotations

import json
from pathlib import Path

import pytest

from run_claim_extraction import main


def test_mock_cli_persists_utf8_report_without_api_calls(tmp_path: Path) -> None:
    output = tmp_path / "claims.json"

    exit_code = main(
        [
            "--text",
            "पृथ्वी एक ग्रह है।",
            "--provider",
            "mock",
            "--output",
            str(output),
        ]
    )

    report = json.loads(output.read_text(encoding="utf-8"))
    assert exit_code == 0
    assert report["schema_version"] == 1
    assert report["api_attempts_used"] == 0
    assert report["results"][0]["source_text"] == "पृथ्वी एक ग्रह है।"
    assert report["results"][0]["claims"] == []


def test_mock_cli_rejects_execution_id_without_experiment(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(
            [
                "--text",
                "Some response.",
                "--provider",
                "mock",
                "--execution-id",
                "execution-1",
            ]
        )

    assert exc_info.value.code == 2
    assert "--execution-id requires --experiment" in capsys.readouterr().err


def test_mock_cli_rejects_non_positive_timeout(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(
            [
                "--text",
                "Some response.",
                "--provider",
                "mock",
                "--request-timeout-seconds",
                "0",
            ]
        )

    assert exc_info.value.code == 2
    assert "--request-timeout-seconds must be a positive finite number" in (
        capsys.readouterr().err
    )
