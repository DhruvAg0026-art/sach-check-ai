"""Score independently reviewed complete response pairs offline without requiring factual claims."""
import argparse
from pathlib import Path

from pydantic import RootModel

from engines.arena_orchestrator import save

from engines.response_robustness import evaluate_response_robustness, review_pair
from engines.reviewed_benchmark import ClaimWorksheet, SourceCapture, SourceWorksheet, digest
from run_benchmark_adjudication import Worksheet
from schemas.adaptive import ArenaReport
from schemas.benchmark import Dataset


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--pair", type=Path, nargs=4, action="append", default=[], metavar="FILE",
        help="Original arena, source capture, source decisions, independent answer decisions (in that order). Repeat per case.")
    parser.add_argument("--claim-decisions", type=Path, action="append", default=[],
        help="Optional independently reviewed claim worksheet; does not change response accuracy eligibility.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    def load(cls, path):
        return cls.model_validate_json(path.read_bytes())

    try:
        if args.output.exists() or args.output.suffix.lower() != ".json":
            raise ValueError("Fresh JSON output required.")
        data = load(Dataset, args.dataset)
        claims = {}
        for path in args.claim_decisions:
            sheet = load(ClaimWorksheet, path)
            if sheet.arena_run_id in claims:
                raise ValueError("Duplicate claim worksheet.")
            claims[sheet.arena_run_id] = sheet
        rows = []
        for arena_file, sources_file, decisions_file, answers_file in args.pair:
            raw = arena_file.read_bytes()
            arena = ArenaReport.model_validate_json(raw)
            rows.append(review_pair(data, arena, digest(raw), load(SourceCapture, sources_file),
                load(SourceWorksheet, decisions_file), load(Worksheet, answers_file),
                claims.pop(arena.arena_run_id, None)))
        if claims:
            raise ValueError("Claim worksheet does not match a supplied original capture.")
        report = evaluate_response_robustness(data, rows)
        # Reuse the atomic UTF-8 checkpoint writer used by existing reports.
        save(RootModel[dict](report), args.output)
    except (ValueError, OSError, KeyError) as exc:
        parser.error("Response scoring stopped (" + type(exc).__name__ +
                     "). Check original preselected captures, matched sources, independent decisions and fresh output.")
    overall = report["overall"]
    print(f"Reviewed response pairs: {overall['reviewed_pairs']}/{overall['cases']}; "
          f"scorable: {overall['scorable_pairs']}/{overall['cases']}. New API calls: 0.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
