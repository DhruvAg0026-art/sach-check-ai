"""CLI for bounded hybrid factual verification and conflict assessment."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from core.config import ConfigurationError
from core.console import configure_console_streams, write_console
from core.llm_client import RequestAttemptBudget
from core.verification_config import VerificationSettings
from engines.source_credibility import load_evidence_report
from engines.source_credibility import DEFAULT_REGISTRY_PATH
from engines.verifier import (
    DEFAULT_ENRICHED_ASSESSMENT_PATH,
    DEFAULT_VERIFICATION_DIRECTORY,
    EvidenceVerificationEngine,
    assess_enriched_evidence,
    load_claim_inputs_and_report_id,
    load_local_source_documents,
    load_source_assessment_report,
    verify_report_inputs,
    write_source_assessment_atomic,
)
from providers.verification_registry import create_verification_provider
from schemas.verification import FactualVerdict


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Compare extracted claims with previously retrieved evidence. "
            "No new search or target-model calls are made."
        )
    )
    parser.add_argument("--claims-file", required=True, type=Path)
    parser.add_argument("--evidence-file", required=True, type=Path)
    parser.add_argument("--assessment-file", required=True, type=Path)
    parser.add_argument(
        "--claim-id",
        action="append",
        dest="claim_ids",
        help="Claim ID to verify; repeat to select multiple claims.",
    )
    parser.add_argument(
        "--provider",
        help="Verifier provider (mock or gemini; defaults to VERIFIER_PROVIDER).",
    )
    parser.add_argument(
        "--max-api-attempts",
        type=int,
        default=2,
        help="Shared verifier API attempt ceiling for this run (default: 2).",
    )
    parser.add_argument(
        "--max-evidence-per-claim",
        type=int,
        help="Override VERIFIER_MAX_EVIDENCE_PER_CLAIM.",
    )
    parser.add_argument(
        "--include-exploratory",
        action="store_true",
        help="Allow provisional review of eligible needs-review/exploratory claims.",
    )
    parser.add_argument(
        "--source-content-file",
        type=Path,
        help=(
            "Optional local JSON source-text overlay; this does not authenticate "
            "the text or fetch URLs."
        ),
    )
    parser.add_argument(
        "--registry-file",
        type=Path,
        default=DEFAULT_REGISTRY_PATH,
        help="Module 5 source registry for re-assessing local content.",
    )
    parser.add_argument(
        "--enriched-assessment-output",
        type=Path,
        default=DEFAULT_ENRICHED_ASSESSMENT_PATH,
        help="Separate output for re-run Module 5 assessments of local content.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_VERIFICATION_DIRECTORY / "module6_verification.json",
        help="Atomic UTF-8 verification report output.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    configure_console_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not 1 <= args.max_api_attempts <= 100:
        parser.error("--max-api-attempts must be from 1 to 100.")
    if (
        args.max_evidence_per_claim is not None
        and not 1 <= args.max_evidence_per_claim <= 20
    ):
        parser.error("--max-evidence-per-claim must be from 1 to 20.")

    input_paths = [
        args.claims_file,
        args.evidence_file,
        args.assessment_file,
    ]
    if args.source_content_file is not None:
        input_paths.append(args.source_content_file)
    output_paths = [args.output]
    if args.source_content_file is not None:
        output_paths.append(args.enriched_assessment_output)
    if any(_same_path(source, output) for source in input_paths for output in output_paths):
        write_console(
            "Output path must not overwrite an input report or content file.\n",
            sys.stderr,
        )
        return 2
    if len({_resolved(path) for path in output_paths}) != len(output_paths):
        write_console("Verification and assessment outputs must use different paths.\n", sys.stderr)
        return 2

    try:
        claims, claim_report_id = load_claim_inputs_and_report_id(args.claims_file)
        evidence_report = load_evidence_report(args.evidence_file)
        source_assessment = load_source_assessment_report(args.assessment_file)
        settings = VerificationSettings.from_env(
            provider_override=args.provider,
        )
        if args.max_evidence_per_claim is not None:
            settings = VerificationSettings(
                provider=settings.provider,
                model=settings.model,
                gemini_api_key=settings.gemini_api_key,
                groq_api_key=settings.groq_api_key,
                request_timeout_seconds=settings.request_timeout_seconds,
                total_timeout_seconds=settings.total_timeout_seconds,
                max_attempts_per_claim=settings.max_attempts_per_claim,
                max_evidence_per_claim=args.max_evidence_per_claim,
            )
        if args.source_content_file is not None:
            documents = load_local_source_documents(args.source_content_file)
            source_assessment = assess_enriched_evidence(
                evidence_report,
                documents,
                registry_path=args.registry_file,
                selected_claim_ids=args.claim_ids,
            )
            write_source_assessment_atomic(
                source_assessment,
                args.enriched_assessment_output,
            )
        verify_report_inputs(
            claims,
            evidence_report,
            source_assessment,
            selected_claim_ids=args.claim_ids,
        )
        attempt_budget = RequestAttemptBudget(args.max_api_attempts)
        provider = create_verification_provider(
            settings,
            attempt_budget=attempt_budget,
        )
        engine = EvidenceVerificationEngine(
            provider,
            settings,
            attempt_budget=attempt_budget,
            include_exploratory=args.include_exploratory,
            max_evidence_per_claim=args.max_evidence_per_claim,
            output_path=args.output,
        )
        report = engine.run(
            claims,
            evidence_report,
            source_assessment,
            selected_claim_ids=args.claim_ids,
            claim_report_id=claim_report_id,
        )
    except (OSError, ValueError, ConfigurationError, TypeError) as exc:
        write_console(
            f"Verification setup failed ({type(exc).__name__}); "
            "check input schemas, model settings, and output paths.\n",
            sys.stderr,
        )
        return 2

    verdict_counts = {
        verdict.value: sum(
            result.factual_verdict is verdict for result in report.results
        )
        for verdict in FactualVerdict
    }
    summary = ", ".join(
        f"{key}={value}" for key, value in verdict_counts.items() if value
    ) or "no results"
    write_console(
        f"Verification report: {args.output}\n"
        f"Claims: {summary}; provisional results remain separately labeled; "
        f"unretrieved claims={len(report.unretrieved_claim_ids)}.\n"
        f"Verifier API attempts={report.api_attempts_used}/"
        f"{report.api_attempt_budget}; search calls=0; "
        f"latency={report.total_request_latency_seconds:.3f}s.\n"
    )
    return int(any(result.provider_error_category for result in report.results))


def _resolved(path: Path) -> str:
    return str(path.resolve()).casefold()


def _same_path(first: Path, second: Path) -> bool:
    return _resolved(first) == _resolved(second)


if __name__ == "__main__":
    raise SystemExit(main())
