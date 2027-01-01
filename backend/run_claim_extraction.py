"""Command-line entry point for source-grounded claim extraction."""

from __future__ import annotations

import argparse
import math
import os
import sys
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from core.config import ConfigurationError, Settings, live_provider
from core.llm_client import create_structured_client
from core.llm_client import LLMClient, RequestAttemptBudget
from engines.claim_extractor import (
    DEFAULT_CLAIMS_DIRECTORY,
    ClaimExtractionEngine,
    load_experiment,
)
from providers.claim_extraction import (
    GeminiClaimExtractionProvider,
    MockClaimExtractionProvider,
)
from schemas.claim import ClaimSourceKind


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Extract claims from raw text or saved Module 2 experiment records. "
            "Extraction is not factual verification."
        )
    )
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--text", help="Raw answer text to extract from.")
    inputs.add_argument(
        "--text-file",
        type=Path,
        help="UTF-8 text file containing the raw answer.",
    )
    inputs.add_argument(
        "--experiment",
        type=Path,
        help="Saved Module 2 experiment JSON.",
    )
    parser.add_argument(
        "--execution-id",
        action="append",
        dest="execution_ids",
        help="Execution ID to extract (repeatable; defaults to all executions).",
    )
    parser.add_argument(
        "--question-context",
        help="Optional question context; it is not treated as an answer claim.",
    )
    parser.add_argument(
        "--provider",
        choices=("gemini", "groq", "mock"),
        default=None,
        help="Extraction provider (default: gemini).",
    )
    parser.add_argument(
        "--model",
        help="Gemini extraction model; defaults to CLAIM_EXTRACTION_MODEL or GEMINI_MODEL.",
    )
    parser.add_argument(
        "--max-api-attempts",
        type=int,
        default=4,
        help="Total API attempt cap across this invocation (default: 4).",
    )
    parser.add_argument(
        "--max-attempts-per-input",
        type=int,
        default=2,
        help="Maximum attempts for one response (default: 2).",
    )
    parser.add_argument(
        "--request-timeout-seconds",
        type=float,
        help="Per-request timeout; defaults to GEMINI_TIMEOUT_SECONDS.",
    )
    parser.add_argument(
        "--total-timeout-seconds",
        type=float,
        help="Per-request total timeout; defaults to GEMINI_TOTAL_TIMEOUT_SECONDS.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output JSON path (default: backend/generated_claims/<report-id>.json).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.max_api_attempts < 1:
        parser.error("--max-api-attempts must be at least 1.")
    if args.max_attempts_per_input < 1:
        parser.error("--max-attempts-per-input must be at least 1.")
    for option_name, value in (
        ("--request-timeout-seconds", args.request_timeout_seconds),
        ("--total-timeout-seconds", args.total_timeout_seconds),
    ):
        if value is not None and (not math.isfinite(value) or value <= 0):
            parser.error(f"{option_name} must be a positive finite number.")
    if args.experiment is None and args.execution_ids:
        parser.error("--execution-id requires --experiment.")
    args.provider = args.provider or live_provider()
    if args.provider != "mock" and args.provider != live_provider():
        parser.error("Selected provider differs from LLM_PROVIDER.")
    if args.provider == "mock" and args.model:
        parser.error("--model applies only to the Gemini provider.")

    budget = RequestAttemptBudget(args.max_api_attempts)
    if args.provider == "mock":
        provider = MockClaimExtractionProvider()
        request_timeout = (
            args.request_timeout_seconds
            if args.request_timeout_seconds is not None
            else 30.0
        )
        total_timeout = (
            args.total_timeout_seconds
            if args.total_timeout_seconds is not None
            else 90.0
        )
    else:
        try:
            settings = Settings.from_env()
        except ConfigurationError as exc:
            parser.error(str(exc))
        selected_model = (
            args.model
            or os.environ.get("CLAIM_EXTRACTION_MODEL", "").strip()
            or settings.model_id
        )
        if not selected_model:
            parser.error("Configure GEMINI_MODEL or pass --model.")
        settings = replace(
            settings.with_model(selected_model),
            gemini_fallback_model=None,
            request_timeout_seconds=(
                args.request_timeout_seconds
                if args.request_timeout_seconds is not None
                else settings.request_timeout_seconds
            ),
            total_timeout_seconds=(
                args.total_timeout_seconds
                if args.total_timeout_seconds is not None
                else settings.total_timeout_seconds
            ),
        )
        client = create_structured_client(
            settings,
            max_total_attempts=args.max_api_attempts,
            max_primary_attempts=args.max_api_attempts,
            attempt_budget=budget,
        )
        provider = GeminiClaimExtractionProvider(
            client,
            requested_model_id=selected_model,
        )
        request_timeout = settings.request_timeout_seconds
        total_timeout = settings.total_timeout_seconds

    output_path = args.output or (
        DEFAULT_CLAIMS_DIRECTORY / f"{uuid4()}.json"
    )
    engine = ClaimExtractionEngine(
        provider,
        attempt_budget=budget,
        max_attempts_per_input=args.max_attempts_per_input,
        request_timeout_seconds=request_timeout,
        total_timeout_seconds=total_timeout,
        output_path=output_path,
    )

    if args.text is not None:
        engine.extract_text(
            args.text,
            question_context=args.question_context,
            source_kind=ClaimSourceKind.RAW_TEXT,
        )
    elif args.text_file is not None:
        try:
            text = args.text_file.read_text(encoding="utf-8")
        except OSError as exc:
            parser.error(f"Cannot read text input: {exc}")
        engine.extract_text(
            text,
            question_context=args.question_context,
            source_kind=ClaimSourceKind.TEXT_FILE,
            source_path=str(args.text_file),
        )
    else:
        try:
            experiment = load_experiment(args.experiment)
        except (OSError, ValueError) as exc:
            parser.error(f"Cannot load Module 2 experiment: {exc}")
        engine.extract_experiment(
            experiment,
            execution_ids=args.execution_ids,
            source_path=str(args.experiment),
        )

    succeeded = sum(result.status.value == "success" for result in engine.report.results)
    failed = sum(result.status.value == "failed" for result in engine.report.results)
    skipped = sum(result.status.value == "skipped" for result in engine.report.results)
    print(
        f"Extraction report: {output_path}\n"
        f"Results: {len(engine.report.results)} "
        f"(success={succeeded}, failed={failed}, skipped={skipped}); "
        f"API attempts={engine.report.api_attempts_used}/"
        f"{engine.report.api_attempt_budget}."
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
