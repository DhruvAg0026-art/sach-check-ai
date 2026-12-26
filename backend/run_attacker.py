"""Command-line entry point for multilingual adversarial prompt generation."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Sequence

from core.config import Settings
from core.llm_client import LLMClient, LLMClientError
from engines.attacker import (
    AdversarialPromptGenerator,
    PromptGenerationError,
    load_seed_questions,
)
from schemas.prompt import AdversarialPrompt, AttackType, Language, SeedQuestion

DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "generated_prompts.json"


def _configure_safe_diagnostics() -> None:
    """Display structured request metadata without logging prompts or secrets."""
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
        help="UTF-8 JSON output path.",
    )
    return parser


def _write_results(path: Path, prompts: Sequence[AdversarialPrompt]) -> None:
    """Persist Pydantic prompt records as readable UTF-8 JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = [prompt.model_dump(mode="json") for prompt in prompts]
    path.write_text(
        json.dumps(serialized, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run prompt generation and return an exit status."""
    _configure_safe_diagnostics()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

    seeds = load_seed_questions()
    if not seeds:
        print("No seed questions are available.", file=sys.stderr)
        return 1

    parser = build_parser(seeds)
    args = parser.parse_args(argv)
    if not 1 <= args.count <= 20:
        parser.error("--count must be between 1 and 20.")

    seed = next(seed for seed in seeds if seed.question_id == args.seed_id)
    language = Language(args.language) if args.language else None
    attack_types = (
        tuple(AttackType(value) for value in args.attack_type)
        if args.attack_type
        else None
    )

    try:
        settings = Settings.from_env()
        with LLMClient(settings) as llm_client:
            prompts = AdversarialPromptGenerator(llm_client).generate(
                seed,
                args.count,
                language=language,
                attack_types=attack_types,
            )
        _write_results(args.output, prompts)
    except (ValueError, LLMClientError, PromptGenerationError, OSError) as exc:
        print(f"Generation failed: {exc}", file=sys.stderr)
        return 1

    for index, prompt in enumerate(prompts, start=1):
        print(f"{index}. [{prompt.language.value} / {prompt.attack_type.value}]")
        print(f"   {prompt.generated_prompt}")
        print(
            f"   Objective: {prompt.attack_objective} "
            f"(difficulty: {prompt.difficulty.value}; "
            f"semantic validity: {prompt.semantic_validity.value})"
        )
        print(
            f"   Model: {prompt.model_id}; "
            f"request: {prompt.request_duration_seconds:.2f}s; "
            f"attempts: {prompt.attempt_count}; "
            f"fallback: {'yes' if prompt.fallback_used else 'no'}"
        )
    print(f"Saved {len(prompts)} prompt(s) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
