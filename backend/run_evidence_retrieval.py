"""CLI for bounded evidence retrieval from saved structured claims."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence
from uuid import uuid4

from core.console import configure_console_streams, write_console
from core.search_budget import SearchCallBudget
from core.search_config import SearchConfigurationError, SearchSettings
from engines.evidence_retriever import (
    DEFAULT_EVIDENCE_DIRECTORY,
    EvidenceRetrievalEngine,
    load_claim_inputs,
)
from providers.search_registry import create_search_provider
from schemas.evidence import RetrievalStatus


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Retrieve unassessed search evidence for source-grounded claims. "
            "This command does not verify claims or assess source credibility."
        )
    )
    parser.add_argument(
        "--claims-file",
        required=True,
        type=Path,
        help="Module 3 report, structured claim, or standalone claim JSON.",
    )
    parser.add_argument(
        "--claim-id",
        action="append",
        dest="claim_ids",
        help="Claim ID to retrieve; repeat to select multiple claims.",
    )
    parser.add_argument(
        "--provider",
        help="Search provider (default: SEARCH_PROVIDER or tavily).",
    )
    parser.add_argument(
        "--max-api-attempts",
        type=int,
        default=4,
        help="Shared provider-call budget for this run (default: 4).",
    )
    parser.add_argument(
        "--max-queries-per-claim",
        type=int,
        help="Override SEARCH_MAX_QUERIES_PER_CLAIM for this run.",
    )
    parser.add_argument(
        "--include-exploratory",
        action="store_true",
        help=(
            "Allow explicitly exploratory retrieval of grounded claims needing "
            "review, or explicit standalone claims."
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        help=(
            "UTF-8 report path (default: generated_evidence/<run-id>.json)."
        ),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    configure_console_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.max_api_attempts < 1:
        parser.error("--max-api-attempts must be at least one.")
    if (
        args.max_queries_per_claim is not None
        and not 1 <= args.max_queries_per_claim <= 10
    ):
        parser.error("--max-queries-per-claim must be from 1 to 10.")

    try:
        claims = load_claim_inputs(args.claims_file)
    except (OSError, ValueError) as exc:
        write_console(
            f"Cannot load claims file ({type(exc).__name__}); "
            "check its path and supported JSON schema.\n",
            sys.stderr,
        )
        return 2
    if not claims:
        write_console("Claims file contains no successful claim records.\n", sys.stderr)
        return 2

    try:
        settings = SearchSettings.from_env(
            provider_override=args.provider,
            max_queries_override=args.max_queries_per_claim,
        )
        provider = create_search_provider(settings.provider, settings)
        output_path = args.output or (
            DEFAULT_EVIDENCE_DIRECTORY / f"{uuid4()}.json"
        )
        engine = EvidenceRetrievalEngine(
            provider,
            settings,
            attempt_budget=SearchCallBudget(args.max_api_attempts),
            max_queries_per_claim=args.max_queries_per_claim,
            output_path=output_path,
        )
    except (SearchConfigurationError, ValueError, TypeError) as exc:
        write_console(f"Search setup failed: {exc}\n", sys.stderr)
        return 2

    try:
        report = engine.run(
            claims,
            include_exploratory=args.include_exploratory,
            selected_claim_ids=args.claim_ids,
        )
    except ValueError as exc:
        parser.error(str(exc))

    counts = {
        status.value: sum(result.status is status for result in report.results)
        for status in RetrievalStatus
    }
    summary = ", ".join(
        f"{status}={count}" for status, count in counts.items() if count
    ) or "no retrieval results"
    evidence_count = sum(
        result.available_evidence_count for result in report.results
    )
    write_console(
        f"Evidence report: {output_path}\n"
        f"Claims: {summary}; distinct sources={evidence_count}; "
        f"search calls={report.api_attempts_used}/"
        f"{report.api_attempt_budget}; "
        f"request latency={report.total_request_latency_seconds:.3f}s.\n"
    )
    return int(
        any(
            result.status
            in {
                RetrievalStatus.PARTIAL_SUCCESS,
                RetrievalStatus.TIMEOUT,
                RetrievalStatus.RATE_LIMITED,
                RetrievalStatus.FAILED,
                RetrievalStatus.BUDGET_EXHAUSTED,
            }
            for result in report.results
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
