"""Capture one exact paired benchmark case. Mock by default; live is explicit."""
import argparse
from pathlib import Path
from uuid import uuid4

from core.adaptive_config import Limits
from core.console import write_console
from engines.attacker import load_seed_questions
from engines.fixed_benchmark import freeze_case, run_fixed
from schemas.benchmark import Dataset

ROOT = Path(__file__).resolve().parent


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, default=ROOT / "data/benchmark_cases.json")
    p.add_argument("--case-id")
    p.add_argument("--list", action="store_true", help="List case IDs without provider calls.")
    p.add_argument("--provider", choices=("mock", "gemini", "groq"), default="mock")
    p.add_argument("--confirm-live", action="store_true",
                   help="Authorize the exact selected case and explicit cumulative budgets.")
    p.add_argument("--allow-unreviewed", action="store_true",
                   help="Allow exploratory live capture; never promote an unreviewed case.")
    p.add_argument("--max-gemini-attempts", type=int)
    p.add_argument("--max-search-attempts", type=int)
    p.add_argument("--max-seconds", type=float)
    p.add_argument("--max-claims-per-response", type=int)
    p.add_argument("--output", type=Path)
    args = p.parse_args(argv)
    try:
        dataset = Dataset.model_validate_json(args.dataset.read_bytes())
        if args.list:
            for case in dataset.cases:
                write_console(f"{case.case_id} [{case.review}]\n")
            return 0
        if not args.case_id:
            p.error("Specify --case-id or --list.")
        snapshot, seed = freeze_case(dataset, args.case_id, load_seed_questions())
        if args.provider in ("gemini", "groq"):
            if (not args.confirm_live or args.max_gemini_attempts is None
                    or args.max_search_attempts is None or args.max_seconds is None
                    or not 1 <= args.max_gemini_attempts <= 20
                    or not 1 <= args.max_search_attempts <= 10
                    or not 0 < args.max_seconds <= 600):
                p.error("Live capture requires explicit confirmation and bounded LLM, search and time caps.")
            if not snapshot.prompt_reviewed and not args.allow_unreviewed:
                p.error("Case or seed references are pending. Approve independent review first or explicitly opt into exploratory capture.")
        elif args.max_gemini_attempts or args.max_search_attempts or args.confirm_live:
            p.error("Mock capture must not authorize live API calls.")
        limits = Limits(max_rounds=1, max_gemini_attempts=args.max_gemini_attempts or 0,
                        max_search_attempts=args.max_search_attempts or 0,
                        max_seconds=args.max_seconds if args.max_seconds is not None else 120,
                        max_claims_per_response=args.max_claims_per_response)
        output = args.output or ROOT / "generated_arena" / f"fixed-{uuid4().hex}.json"
        result = run_fixed(snapshot, seed, limits, args.provider, output)
    except (OSError, ValueError):
        p.error("Invalid case, limits or output; inspect the local inputs.")
    write_console(f"Fixed case {snapshot.case.case_id}: {result.stop_reason}; "
                  f"synthetic={result.synthetic}; attempts={result.usage.attempts}; report={output}\n")
    return int(result.stop_reason != "round_limit")


if __name__ == "__main__":
    raise SystemExit(main())
