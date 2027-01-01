"""Staged benchmark workflow. No providers outside expressly authorized commands."""
import argparse
from pathlib import Path

from core.adaptive_config import Limits, StopArena
from core.console import write_console
from engines.reviewed_benchmark import (SourceCapture, SourceWorksheet, ClaimWorksheet,
    prepare_sources, approve_dataset, run_capture, prepare_claims, verify_reviewed, digest, claim_kind)
from schemas.adaptive import ArenaReport
from schemas.benchmark import Dataset

ROOT = Path(__file__).resolve().parent


def load(cls, path):
    return cls.model_validate_json(path.read_bytes())


def fresh(path):
    if path.exists() or path.suffix.lower() != ".json":
        raise ValueError("Use fresh JSON outputs.")
    path.parent.mkdir(parents=True, exist_ok=True)


def write(path, record):
    fresh(path)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(record.model_dump_json(indent=2) + "\n")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="step", required=True)
    for step in ("sources", "approve", "capture", "claims", "verify"):
        sub = subs.add_parser(step)
        sub.add_argument("--dataset", type=Path, default=ROOT / "data/benchmark_cases.json")
        sub.add_argument("--output", required=True, type=Path)
        if step == "sources":
            sub.add_argument("--case-id", action="append", required=True)
            sub.add_argument("--worksheet", required=True, type=Path)
            sub.add_argument("--confirm-fetch", action="store_true")
        else:
            sub.add_argument("--sources", required=True, type=Path)
            sub.add_argument("--source-decisions", required=True, type=Path)
        if step == "capture":
            sub.add_argument("--case-id", required=True)
            sub.add_argument("--max-llm-attempts", "--max-gemini-attempts", dest="max_gemini_attempts", required=True, type=int)
            sub.add_argument("--max-seconds", required=True, type=float)
            sub.add_argument("--confirm-live", action="store_true")
        if step in {"claims", "verify"}:
            sub.add_argument("--arena-file", required=True, type=Path)
        if step == "verify":
            sub.add_argument("--claim-decisions", required=True, type=Path)
            sub.add_argument("--confirm-live", action="store_true")
            sub.add_argument("--max-new-attempts", required=True, type=int)
    a = p.parse_args(argv)
    try:
        fresh(a.output)
        data = load(Dataset, a.dataset)
        if a.step == "sources":
            if not a.confirm_fetch:
                p.error("Explicit --confirm-fetch required; direct HTTPS, no Gemini/Tavily.")
            fresh(a.worksheet)
            if a.output.resolve() == a.worksheet.resolve():
                raise ValueError("Separate source capture and worksheet required.")
            sources, worksheet = prepare_sources(data, a.case_id)
            write(a.output, sources)
            write(a.worksheet, worksheet)
        else:
            sources = load(SourceCapture, a.sources)
            sheet = load(SourceWorksheet, a.source_decisions)
            if a.step == "approve":
                write(a.output, approve_dataset(data, sources, sheet))
            elif a.step == "capture":
                if not a.confirm_live or not 6 <= a.max_gemini_attempts <= 20 or not 0 < a.max_seconds <= 600:
                    p.error("Explicit live authorization, 6–20 cumulative attempts and <=600s required.")
                limits = Limits(max_gemini_attempts=a.max_gemini_attempts,
                                max_search_attempts=0, max_seconds=a.max_seconds)
                result = run_capture(data, sources, sheet, a.case_id, limits, a.output)
                write_console(f"Capture: {result.stop_reason}; attempts={result.usage.attempts}\n")
                return int(result.stop_reason != "awaiting_claim_review")
            else:
                raw = a.arena_file.read_bytes()
                arena = ArenaReport.model_validate_json(raw)
                if a.step == "claims":
                    review = prepare_claims(arena, digest(raw), data, sources, sheet)
                    write(a.output, review)
                    kinds = [claim_kind(d.claim) for r in review.responses for d in r.claims]
                    write_console("Claim review required: " + ", ".join(
                        f"{k}={kinds.count(k)}" for k in ("factual", "non_factual", "unresolved"))
                        + ". No automatic decisions.\n")
                else:
                    if not 0 <= a.max_new_attempts <= 20 or (a.max_new_attempts > 0 and not a.confirm_live):
                        p.error("Explicit live authorization and bounded new verifier attempts required; zero permits no calls.")
                    result = verify_reviewed(arena, digest(raw), data, sources, sheet,
                        load(ClaimWorksheet, a.claim_decisions), a.output, a.max_new_attempts)
                    write_console(f"Verification: {result.stop_reason}; cumulative attempts={result.usage.attempts}\n")
                    return int(result.stop_reason != "round_limit")
    except (OSError, ValueError, KeyError, StopArena) as exc:
        p.error(f"Review workflow stopped ({type(exc).__name__}); check inputs, actual approvals, budgets and output names.")
    write_console(f"Saved {a.output}. No automatic approvals or LLM calls.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
