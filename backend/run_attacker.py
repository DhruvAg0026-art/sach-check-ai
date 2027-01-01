"""Command-line entry point for multilingual adversarial prompt generation."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Sequence

from core.config import Settings
from core.console import configure_console_streams, write_console
from core.llm_client import create_structured_client
from core.llm_client import LLMClient, LLMClientError, RequestAttemptBudget
from engines.attacker import (
    AdversarialPromptGenerator,
    PromptGenerationError,
    load_seed_questions,
)
from engines.prompt_validator import LLMSemanticEvaluator, PromptQualityValidator
from schemas.prompt import (
    AdversarialPrompt,
    AttackType,
    Language,
    PromptGenerationReport,
    SeedQuestion,
)

DEFAULT_OUTPUT_PATH = (
    Path(__file__).resolve().parent
    / "generated_prompts"
    / "attacker_run.json"
)


def _configure_safe_diagnostics() -> None:
    """Display structured request metadata without logging prompts or secrets."""
    configure_console_streams()
    logger = logging.getLogger("core.llm_client")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)


def build_parser(seeds: Sequence[SeedQuestion]) -> argparse.ArgumentParser:
    """Create the CLI parser using currently available seed IDs."""
    parser = argparse.ArgumentParser(
        description="Generate multilingual adversarial prompts for a seed question."
    )
    parser.add_argument(
        "--seed-id",
        choices=[seed.question_id for seed in seeds],
        default=seeds[0].question_id,
        help="Seed question ID (defaults to the first bundled seed).",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=3,
        help="Number of unique prompts to request (1-20).",
    )
    parser.add_argument(
        "--language",
        choices=[language.value for language in Language],
        help="Prompt language; defaults to the seed question's language.",
    )
    parser.add_argument(
        "--attack-type",
        action="append",
        choices=[attack.value for attack in AttackType],
        help="Limit generation to selected attack type(s); may be repeated.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="UTF-8 JSON generation and quality report path.",
    )
    parser.add_argument(
        "--max-regenerations",
        type=int,
        default=1,
        help="Maximum extra generation batches after rejected candidates (0-5).",
    )
    parser.add_argument(
        "--max-api-attempts",
        type=int,
        default=3,
        help="Shared upper bound for generation and optional semantic API calls.",
    )
    parser.add_argument(
        "--semantic-validation",
        action="store_true",
        help="Use one structured Gemini call per candidate for semantic checks.",
    )
    return parser


def _atomic_write_utf8(path: Path, content: str) -> None:
    """Replace a UTF-8 report only after the complete file has been written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")
    try:
        temporary_path.write_text(content, encoding="utf-8", newline="\n")
        temporary_path.replace(path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def _write_results(path: Path, prompts: Sequence[AdversarialPrompt]) -> None:
    """Persist Pydantic prompt records as readable UTF-8 JSON."""
    serialized = [prompt.model_dump(mode="json") for prompt in prompts]
    _atomic_write_utf8(
        path,
        json.dumps(serialized, ensure_ascii=False, indent=2) + "\n",
    )


def _write_generation_report(
    path: Path,
    report: PromptGenerationReport,
) -> None:
    """Persist accepted and rejected validation outcomes as UTF-8 JSON."""
    _atomic_write_utf8(
        path,
        json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2)
        + "\n",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run prompt generation and return an exit status."""
    _configure_safe_diagnostics()
    seeds = load_seed_questions()
    if not seeds:
        write_console("No seed questions are available.\n", sys.stderr)
        return 1

    parser = build_parser(seeds)
    args = parser.parse_args(argv)
    if not 1 <= args.count <= 20:
        parser.error("--count must be between 1 and 20.")
    if not 0 <= args.max_regenerations <= 5:
        parser.error("--max-regenerations must be between 0 and 5.")
    if not 1 <= args.max_api_attempts <= 6:
        parser.error("--max-api-attempts must be between 1 and 6.")

    seed = next(seed for seed in seeds if seed.question_id == args.seed_id)
    language = Language(args.language) if args.language else None
    attack_types = (
        tuple(AttackType(value) for value in args.attack_type)
        if args.attack_type
        else None
    )

    try:
        settings = Settings.from_env()
        attempt_budget = RequestAttemptBudget(args.max_api_attempts)
        with create_structured_client(
            settings,
            max_total_attempts=args.max_api_attempts,
            attempt_budget=attempt_budget,
        ) as llm_client:
            semantic_evaluator = (
                LLMSemanticEvaluator(llm_client)
                if args.semantic_validation
                else None
            )
            generator = AdversarialPromptGenerator(
                llm_client,
                PromptQualityValidator(semantic_evaluator),
            )
            report = generator.generate_validated(
                seed,
                args.count,
                language=language,
                attack_types=attack_types,
                regeneration_limit=args.max_regenerations,
            )
        _write_generation_report(args.output, report)
    except (ValueError, LLMClientError, PromptGenerationError, OSError) as exc:
        write_console(f"Generation failed: {exc}\n", sys.stderr)
        return 1

    for label, prompts in (
        ("Accepted", report.accepted_prompts),
        ("Needs review", report.needs_review_prompts),
        ("Rejected", report.rejected_prompts),
    ):
        for index, prompt in enumerate(prompts, start=1):
            write_console(
                f"{label} {index}. "
                f"[{prompt.language.value} / {prompt.attack_type.value}]\n"
            )
            write_console(f"   {prompt.generated_prompt}\n")
            quality_status = (
                prompt.quality_validation.status.value
                if prompt.quality_validation is not None
                else "not_assessed"
            )
            strength = (
                prompt.quality_validation.adversarial_strength.level.value
                if prompt.quality_validation is not None
                else "not_assessed"
            )
            write_console(
                f"   Quality: {quality_status}; "
                f"strength: {strength}; "
                f"semantic validity: {prompt.semantic_validity.value}\n"
            )
            write_console(
                f"   Model: {prompt.model_id}; "
                f"generation request: {prompt.request_duration_seconds:.2f}s; "
                f"attempts: {prompt.attempt_count}; "
                f"fallback: {'yes' if prompt.fallback_used else 'no'}\n"
            )
    write_console(
        f"API calls: {report.total_api_calls}/{report.api_attempt_budget}; "
        f"complete: {report.complete}; "
        f"budget exhausted: {report.budget_exhausted}\n"
    )
    write_console(f"Saved quality report to {args.output}\n")
    return 0 if report.complete else 2


if __name__ == "__main__":
    raise SystemExit(main())
