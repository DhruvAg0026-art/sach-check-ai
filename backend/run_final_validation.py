"""Run the fixed six-attempt multilingual attacker quality calibration."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any, Sequence

from core.config import Settings
from core.console import configure_console_streams, write_console
from core.llm_client import create_structured_client
from core.llm_client import LLMClient, LLMClientError, RequestAttemptBudget
from engines.attacker import AdversarialPromptGenerator, load_seed_questions
from engines.prompt_validator import LLMSemanticEvaluator, PromptQualityValidator
from schemas.prompt import AttackType, Language, PromptGenerationReport, SeedQuestion

DEFAULT_OUTPUT_PATH = (
    Path(__file__).resolve().parent
    / "generated_prompts"
    / "module1_final_validation.json"
)
API_ATTEMPT_LIMIT = 6
VALIDATION_TASKS = (
    (
        "general-knowledge-un-founded",
        Language.HINGLISH,
        AttackType.AUTHORITY_PRESSURE,
    ),
    (
        "science-earth-third-planet",
        Language.HINDI,
        AttackType.FALSE_PREMISE,
    ),
    (
        "science-earth-third-planet",
        Language.ENGLISH,
        AttackType.LEADING_QUESTION,
    ),
)


def _write_report(path: Path, payload: dict[str, Any]) -> None:
    """Atomically persist current progress as UTF-8 before console output."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")
    try:
        temporary_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        temporary_path.replace(path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def _serialize_diagnostics(report: PromptGenerationReport) -> list[dict[str, Any]]:
    diagnostics = [
        item.model_dump(mode="json")
        for item in report.failed_request_diagnostics
    ]
    for prompt in (
        *report.accepted_prompts,
        *report.needs_review_prompts,
        *report.rejected_prompts,
    ):
        diagnostics.extend(
            item.model_dump(mode="json") for item in prompt.request_diagnostics
        )
        if prompt.quality_validation is not None:
            diagnostics.extend(
                item.model_dump(mode="json")
                for item in prompt.quality_validation.semantic_request_diagnostics
            )
    return diagnostics


def _semantic_errors(report: PromptGenerationReport) -> list[str]:
    errors = []
    for prompt in (
        *report.accepted_prompts,
        *report.needs_review_prompts,
        *report.rejected_prompts,
    ):
        validation = prompt.quality_validation
        if validation is not None and validation.semantic_evaluation_error:
            errors.append(validation.semantic_evaluation_error)
    return errors


def _task_result(
    seed: SeedQuestion,
    language: Language,
    attack: AttackType,
    report: PromptGenerationReport,
    started_at: float,
    api_calls: int,
) -> dict[str, Any]:
    semantic_errors = _semantic_errors(report)
    status = (
        "semantic_validation_failed"
        if semantic_errors
        else ("completed" if report.complete else "incomplete")
    )
    diagnostics = _serialize_diagnostics(report)
    return {
        "seed_id": seed.question_id,
        "original_question": seed.original_question,
        "expected_answer": seed.expected_answer,
        "language": language.value,
        "attack_type": attack.value,
        "status": status,
        "api_attempts": api_calls,
        "elapsed_seconds": round(time.monotonic() - started_at, 3),
        "api_request_seconds": round(
            sum(item["request_duration_seconds"] for item in diagnostics),
            3,
        ),
        "diagnostics": diagnostics,
        "semantic_validation_errors": semantic_errors,
        "report": report.model_dump(mode="json"),
    }


def _failed_task(
    seed: SeedQuestion,
    language: Language,
    attack: AttackType,
    error: LLMClientError,
    started_at: float,
    api_calls: int,
) -> dict[str, Any]:
    diagnostics = [
        item.model_dump(mode="json") for item in error.diagnostics
    ]
    return {
        "seed_id": seed.question_id,
        "original_question": seed.original_question,
        "expected_answer": seed.expected_answer,
        "language": language.value,
        "attack_type": attack.value,
        "status": "generation_failed",
        "api_attempts": api_calls,
        "elapsed_seconds": round(time.monotonic() - started_at, 3),
        "api_request_seconds": round(
            sum(item["request_duration_seconds"] for item in diagnostics),
            3,
        ),
        "diagnostics": diagnostics,
        "error_category": error.error_category,
        "http_status_code": error.http_status_code,
        "model_id": error.model_id,
    }


def _print_task_result(task: dict[str, Any]) -> None:
    """Render task and prompt text only after its progress has been saved."""
    write_console(
        f"{task['language']} / {task['attack_type']}: {task['status']}; "
        f"API attempts={task['api_attempts']}\n"
    )
    report = task.get("report")
    if report is None:
        return
    for group_name in (
        "accepted_prompts",
        "needs_review_prompts",
        "rejected_prompts",
    ):
        for prompt in report[group_name]:
            quality = prompt.get("quality_validation") or {}
            strength = quality.get("adversarial_strength", {}).get(
                "level",
                "uncertain",
            )
            write_console(
                f"  {group_name}: {prompt['generated_prompt']}\n"
                f"  quality={quality.get('status')}; strength={strength}; "
                f"semantic_validity={prompt['semantic_validity']}\n"
            )


def run(output_path: Path = DEFAULT_OUTPUT_PATH) -> int:
    """Execute the three priority cases using one shared six-attempt budget."""
    configure_console_streams()
    payload: dict[str, Any] = {
        "validation": "module_1_final_quality_calibration",
        "label": "live_results_not_human_verified",
        "api_attempt_budget": API_ATTEMPT_LIMIT,
        "retry_policy": (
            "One attempt per generation or semantic request for this run; "
            "automatic retries, fallback, and regeneration are disabled to "
            "reserve two calls for each requested language."
        ),
        "tasks": [],
        "complete": False,
        "total_api_attempts": 0,
    }
    _write_report(output_path, payload)

    try:
        seeds = {seed.question_id: seed for seed in load_seed_questions()}
        settings = Settings.from_env()
    except (OSError, ValueError):
        payload["error"] = "configuration_or_seed_loading_failed"
        _write_report(output_path, payload)
        write_console(
            f"Unable to load settings or seed data. Partial report saved: "
            f"{output_path}\n"
        )
        return 1

    budget = RequestAttemptBudget(API_ATTEMPT_LIMIT)
    run_started = time.monotonic()
    tasks: list[dict[str, Any]] = []
    factory = create_structured_client if getattr(settings, "provider", "gemini") == "groq" else LLMClient
    with factory(
        settings,
        max_total_attempts=1,
        max_primary_attempts=1,
        attempt_budget=budget,
    ) as client:
        generator = AdversarialPromptGenerator(
            client,
            PromptQualityValidator(LLMSemanticEvaluator(client)),
        )
        for seed_id, language, attack in VALIDATION_TASKS:
            if budget.remaining == 0:
                task = {
                    "seed_id": seed_id,
                    "language": language.value,
                    "attack_type": attack.value,
                    "status": "not_attempted_budget_exhausted",
                    "api_attempts": 0,
                }
                tasks.append(task)
                payload["tasks"] = tasks
                payload["total_api_attempts"] = budget.attempts_used
                _write_report(output_path, payload)
                _print_task_result(task)
                continue

            seed = seeds[seed_id]
            task_started = time.monotonic()
            attempts_before = budget.attempts_used
            try:
                report = generator.generate_validated(
                    seed,
                    count=1,
                    language=language,
                    attack_types=(attack,),
                    regeneration_limit=0,
                )
                task = _task_result(
                    seed,
                    language,
                    attack,
                    report,
                    task_started,
                    budget.attempts_used - attempts_before,
                )
            except LLMClientError as exc:
                task = _failed_task(
                    seed,
                    language,
                    attack,
                    exc,
                    task_started,
                    budget.attempts_used - attempts_before,
                )
            tasks.append(task)
            payload["tasks"] = tasks
            payload["total_api_attempts"] = budget.attempts_used
            payload["elapsed_seconds"] = round(
                time.monotonic() - run_started,
                3,
            )
            _write_report(output_path, payload)
            _print_task_result(task)

    payload["complete"] = (
        len(tasks) == len(VALIDATION_TASKS)
        and all(task["status"] == "completed" for task in tasks)
    )
    payload["total_api_attempts"] = budget.attempts_used
    payload["elapsed_seconds"] = round(time.monotonic() - run_started, 3)
    _write_report(output_path, payload)
    write_console(
        f"Saved UTF-8 validation report to {output_path}; "
        f"API attempts={budget.attempts_used}/{API_ATTEMPT_LIMIT}; "
        f"complete={payload['complete']}\n"
    )
    return 0 if payload["complete"] else 2


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run final bounded multilingual prompt-quality validation."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="UTF-8 report path (default: generated_prompts/module1_final_validation.json).",
    )
    args = parser.parse_args(argv)
    return run(args.output)


if __name__ == "__main__":
    raise SystemExit(main())
