"""CLI for stateless baseline and adversarial target-model execution."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Sequence

from core.console import configure_console_streams, write_console
from core.llm_client import RequestAttemptBudget
from core.target_config import TargetConfigurationError, TargetSettings
from engines.attacker import load_seed_questions
from engines.target import (
    DEFAULT_RESULTS_DIRECTORY,
    TargetExecutionEngine,
    load_prompt_candidates,
)
from providers.registry import create_provider
from schemas.prompt import SeedQuestion
from schemas.target import ExecutionStatus

DEFAULT_REPORT = (
    Path(__file__).resolve().parent
    / "generated_prompts"
    / "module1_final_validation.json"
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run stateless baseline/adversarial prompts against one target model."
    )
    parser.add_argument(
        "--seed-id",
        action="append",
        help="Seed question ID; may be repeated. Required to bound execution scope.",
    )
    parser.add_argument(
        "--adversarial-report",
        type=Path,
        default=DEFAULT_REPORT,
        help="Saved Module 1 JSON report (default: generated_prompts/module1_final_validation.json).",
    )
    parser.add_argument(
        "--provider",
        help="Explicit target provider (gemini or mock; defaults to TARGET_PROVIDER).",
    )
    parser.add_argument(
        "--model",
        help="Explicit target model ID; defaults to TARGET_MODEL, never GEMINI_MODEL.",
    )
    parser.add_argument(
        "--max-api-attempts",
        type=int,
        help="Target-only shared API attempt ceiling; defaults to TARGET_MAX_ATTEMPTS.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="UTF-8 result path (default: generated_results/target-<experiment-id>.json).",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--baseline-only",
        action="store_true",
        help="Execute only the selected seeds' original questions.",
    )
    mode.add_argument(
        "--comparison",
        action="store_true",
        help="Execute accepted adversarial candidates with baseline pairs.",
    )
    parser.add_argument(
        "--include-needs-review",
        action="store_true",
        help="Explicitly opt into experimental needs-review candidates.",
    )
    return parser


def _selected_seeds(
    all_seeds: Sequence[SeedQuestion],
    seed_ids: Sequence[str],
    parser: argparse.ArgumentParser,
) -> list[SeedQuestion]:
    by_id = {seed.question_id: seed for seed in all_seeds}
    unknown = [seed_id for seed_id in seed_ids if seed_id not in by_id]
    if unknown:
        parser.error(f"Unknown seed ID(s): {', '.join(unknown)}")
    selected_ids = set(seed_ids)
    return [seed for seed in all_seeds if seed.question_id in selected_ids]


def main(argv: Sequence[str] | None = None) -> int:
    configure_console_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.seed_id:
        parser.error("Provide at least one --seed-id to bound execution.")
    if args.max_api_attempts is not None and args.max_api_attempts < 1:
        parser.error("--max-api-attempts must be at least one.")
    if args.include_needs_review and args.baseline_only:
        parser.error("--include-needs-review cannot be used with --baseline-only.")

    all_seeds = load_seed_questions()
    seeds = _selected_seeds(all_seeds, args.seed_id, parser)
    provider_name = args.provider or os.environ.get("TARGET_PROVIDER", "gemini")
    try:
        settings = TargetSettings.from_env(
            provider_override=provider_name,
            model_override=args.model,
            max_attempts_override=args.max_api_attempts,
        )
    except TargetConfigurationError as exc:
        write_console(f"Target configuration failed: {exc}\n", sys.stderr)
        return 2

    attempt_budget = RequestAttemptBudget(settings.max_attempts)
    try:
        provider = create_provider(settings.provider, settings)
        engine = TargetExecutionEngine(
            settings,
            provider,
            attempt_budget=attempt_budget,
            attacker_model_id=os.environ.get("GEMINI_MODEL"),
        )
    except (ValueError, TypeError) as exc:
        write_console(
            f"Target setup failed ({type(exc).__name__}); check the selected "
            "provider and target configuration.\n",
            sys.stderr,
        )
        return 2

    output_path = args.output or (
        DEFAULT_RESULTS_DIRECTORY
        / f"target-{engine.experiment.experiment_id}.json"
    )
    engine.set_output_path(output_path)
    try:
        engine.persist()
        if args.baseline_only:
            for seed in seeds:
                engine.run_baseline(seed)
            engine.experiment.complete = True
            engine.persist()
        else:
            if not args.adversarial_report.is_file():
                write_console(
                    f"Module 1 prompt report not found: {args.adversarial_report}\n",
                    sys.stderr,
                )
                return 2
            candidates = load_prompt_candidates(args.adversarial_report)
            selected_seed_ids = {seed.question_id for seed in seeds}
            candidates = [
                candidate
                for candidate in candidates
                if candidate.prompt.question_id in selected_seed_ids
            ]
            engine.run_batch(
                seeds,
                candidates,
                include_needs_review=args.include_needs_review,
            )
    except (OSError, ValueError) as exc:
        write_console(
            f"Target execution failed ({type(exc).__name__}); "
            "inspect the saved experiment and target configuration.\n",
            sys.stderr,
        )
        return 1

    statuses = {
        status.value: sum(
            execution.status is status for execution in engine.experiment.executions
        )
        for status in ExecutionStatus
    }
    summary = ", ".join(
        f"{status}={count}" for status, count in statuses.items() if count
    ) or "no executions"
    write_console(
        f"Experiment {engine.experiment.experiment_id}: {summary}; "
        f"target attempts={engine.experiment.api_attempts_used}/"
        f"{engine.experiment.api_attempt_budget}; "
        f"latency={engine.experiment.total_target_latency_seconds:.3f}s\n"
    )
    write_console(f"Saved UTF-8 results to {output_path}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
