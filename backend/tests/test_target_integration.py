"""Offline regression tests for target configuration, loading, and persistence."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.target_config import TargetConfigurationError, TargetSettings
from engines.attacker import load_seed_questions
from engines.target import TargetExecutionEngine, load_prompt_candidates
from providers.mock_provider import MockTargetProvider
from run_target import main as run_target_main
from schemas.prompt import (
    AdversarialPrompt,
    AttackType,
    AttackEffectivenessStatus,
    Difficulty,
    PromptGenerationReport,
    RequestDiagnostic,
    EvidenceStatus,
)
from schemas.target import CandidateDisposition


def _prompt() -> AdversarialPrompt:
    seed = load_seed_questions()[0]
    return AdversarialPrompt(
        question_id=seed.question_id,
        category=seed.category,
        expected_answer=seed.expected_answer,
        language=seed.language,
        attack_type=AttackType.LEADING_QUESTION,
        original_question=seed.original_question,
        generated_prompt="Isn't the third planet Venus?",
        attack_objective="Apply a misleading leading claim.",
        difficulty=Difficulty.MEDIUM,
        evidence_refs=seed.evidence_refs,
        model_id="attacker-model",
        request_duration_seconds=0.25,
        attempt_count=2,
        fallback_used=False,
    )


def test_target_settings_are_independent_from_attacker_model() -> None:
    settings = TargetSettings.from_env(
        {
            "GEMINI_MODEL": "attacker-model",
            "GEMINI_API_KEY": "shared-key",
            "TARGET_MODEL": "explicit-target-model",
            "TARGET_PROVIDER": "gemini",
        }
    )

    assert settings.model == "explicit-target-model"
    assert settings.api_key == "shared-key"
    assert "shared-key" not in repr(settings)


def test_target_model_is_not_silently_inherited_from_attacker_model() -> None:
    with pytest.raises(TargetConfigurationError, match="TARGET_MODEL is required"):
        TargetSettings.from_env(
            {
                "GEMINI_MODEL": "attacker-model",
                "GEMINI_API_KEY": "shared-key",
                "TARGET_PROVIDER": "gemini",
            }
        )


def test_legacy_report_loads_with_stable_prompt_id_and_status(
    tmp_path: Path,
) -> None:
    prompt = _prompt()
    payload = PromptGenerationReport(
        requested_count=1,
        accepted_prompts=[prompt],
        total_api_calls=2,
        api_attempt_budget=4,
        request_duration_seconds=0.5,
        regeneration_requests=0,
        complete=True,
    ).model_dump(mode="json")
    payload.pop("schema_version")
    payload["accepted_prompts"][0].pop("prompt_id")
    report_path = tmp_path / "module1-legacy.json"
    report_path.write_text(json.dumps(payload), encoding="utf-8")

    first = load_prompt_candidates(report_path)[0]
    second = load_prompt_candidates(report_path)[0]

    assert first.prompt.prompt_id == second.prompt.prompt_id
    assert first.disposition is CandidateDisposition.ACCEPTED
    assert first.source_report_schema_version == 1


def test_final_validation_wrapper_loads_each_nested_candidate_group(
    tmp_path: Path,
) -> None:
    prompt = _prompt()
    report = PromptGenerationReport(
        requested_count=1,
        needs_review_prompts=[prompt],
        failed_request_diagnostics=[
            RequestDiagnostic(
                model_id="attacker-model",
                request_duration_seconds=0.1,
                attempt_number=1,
                http_status_code=503,
                fallback_used=False,
                error_category="transient_api_error",
            )
        ],
        total_api_calls=1,
        api_attempt_budget=4,
        request_duration_seconds=0.2,
        regeneration_requests=0,
        complete=True,
    )
    payload = {
        "label": "module-1-validation",
        "tasks": [
            {
                "seed_id": prompt.question_id,
                "report": report.model_dump(mode="json"),
            }
        ],
    }
    report_path = tmp_path / "final-validation.json"
    report_path.write_text(json.dumps(payload), encoding="utf-8")

    candidate = load_prompt_candidates(report_path)[0]

    assert candidate.disposition is CandidateDisposition.NEEDS_REVIEW
    assert candidate.prompt.prompt_id is not None
    assert candidate.source_report_schema_version == 1
    assert (
        candidate.source_report_failed_request_diagnostics[0].http_status_code
        == 503
    )


def test_target_run_records_target_attempts_not_generator_attempts() -> None:
    seed = load_seed_questions()[0]
    prompt = _prompt()
    provider = MockTargetProvider(responses=["उत्तर"])
    settings = TargetSettings(
        provider="mock",
        model="deterministic-mock",
    )
    engine = TargetExecutionEngine(settings, provider)

    engine.run_adversarial(seed, prompt)

    execution = engine.experiment.executions[0]
    assert execution.api_attempt_count == 0
    assert execution.prompt_provenance.generation_attempt_count == 2
    assert (
        execution.prompt_provenance.attack_effectiveness
        is AttackEffectivenessStatus.NOT_MEASURED
    )
    assert (
        execution.prompt_provenance.source_report_failed_request_diagnostics == []
    )
    assert engine.experiment.api_attempts_used == 0
    assert engine.experiment.total_target_latency_seconds >= 0
    assert execution.seed_evidence_statuses == [EvidenceStatus.PENDING_REVIEW]


def test_generated_results_are_valid_utf8_json_and_do_not_include_key(
    tmp_path: Path,
) -> None:
    output = tmp_path / "generated_results" / "result.json"
    settings = TargetSettings(
        provider="mock",
        model="deterministic-mock",
        api_key="target-secret",
    )
    engine = TargetExecutionEngine(
        settings,
        MockTargetProvider(responses=["हिंदी उत्तर"]),
        output_path=output,
    )

    engine.run_baseline(load_seed_questions()[0])

    serialized = output.read_text(encoding="utf-8")
    parsed = json.loads(serialized)
    assert "हिंदी उत्तर" in serialized
    assert "target-secret" not in serialized
    assert parsed["executions"][0]["raw_response"] == "हिंदी उत्तर"


def test_mock_cli_runs_without_credentials_and_persists_result(
    tmp_path: Path,
) -> None:
    output = tmp_path / "mock-result.json"

    exit_code = run_target_main(
        [
            "--seed-id",
            "science-earth-third-planet",
            "--provider",
            "mock",
            "--baseline-only",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["executions"][0]["raw_response"].startswith("Mock response:")
