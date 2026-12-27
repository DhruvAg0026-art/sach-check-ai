"""CLI for local source-quality and independence assessment."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from core.console import configure_console_streams, write_console
from engines.source_credibility import (
    DEFAULT_ASSESSMENT_DIRECTORY,
    DEFAULT_REGISTRY_PATH,
    SourceCredibilityAssessmentEngine,
    load_evidence_report,
    load_source_registry,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Assess source-quality metadata from a saved evidence report. "
            "This command makes no API calls and does not verify factual claims."
        )
    )
    parser.add_argument(
        "--evidence-file",
        required=True,
        type=Path,
        help="Saved Module 4 evidence retrieval report.",
    )
    parser.add_argument(
        "--claim-id",
        action="append",
        dest="claim_ids",
        help="Claim ID to assess; repeat to select multiple claims.",
    )
    parser.add_argument(
        "--registry-file",
        type=Path,
        default=DEFAULT_REGISTRY_PATH,
        help="JSON source registry (default: backend/data/source_registry.json).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=(
            DEFAULT_ASSESSMENT_DIRECTORY / "module5_source_assessment.json"
        ),
        help=(
            "UTF-8 assessment output (default: "
            "backend/generated_assessments/module5_source_assessment.json)."
        ),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    configure_console_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if _same_path(args.evidence_file, args.output):
        write_console(
            "Output path must not overwrite the source evidence report.\n",
            sys.stderr,
        )
        return 2

    try:
        evidence_report = load_evidence_report(args.evidence_file)
        registry = load_source_registry(args.registry_file)
    except ValueError as exc:
        write_console(f"{exc}\n", sys.stderr)
        return 2

    engine = SourceCredibilityAssessmentEngine(
        registry,
        output_path=args.output,
    )
    try:
        report = engine.assess_report(
            evidence_report,
            selected_claim_ids=args.claim_ids,
        )
    except ValueError as exc:
        write_console(f"Source assessment failed: {exc}\n", sys.stderr)
        return 2

    summary = report.summary
    category_distribution = ", ".join(
        f"{category}={count}"
        for category, count in sorted(summary.source_category_distribution.items())
    ) or "none"
    tier_distribution = ", ".join(
        f"{tier}={count}"
        for tier, count in sorted(summary.credibility_tier_distribution.items())
    ) or "none"
    write_console(
        f"Source assessment report: {args.output}\n"
        f"Sources assessed: {summary.assessed_source_count}; "
        f"registry matches={summary.registry_match_count}; "
        f"unmatched={summary.registry_unmatched_count}; "
        f"missing publication dates={summary.missing_publication_date_count}; "
        f"incomplete evidence={summary.incomplete_evidence_count}.\n"
        f"Categories: {category_distribution}\n"
        f"Credibility tiers: {tier_distribution}\n"
        f"Independence groups: {summary.source_independence_group_count}; "
        f"external search API calls=0; LLM API calls=0.\n"
    )
    return 0


def _same_path(first: Path, second: Path) -> bool:
    return first.resolve() == second.resolve()


if __name__ == "__main__":
    raise SystemExit(main())
