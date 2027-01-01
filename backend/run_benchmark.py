"""Score saved reports only. Supplying a cap never enables a live request."""
import argparse
from pathlib import Path

from core.console import write_console
from engines.arena_orchestrator import save
from engines.benchmark_engine import evaluate
from schemas.adaptive import ArenaReport
from schemas.benchmark import Dataset
from schemas.repair import RepairReport

ROOT = Path(__file__).resolve().parent


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, default=ROOT / "data/benchmark_cases.json")
    p.add_argument("--arena-file", type=Path, action="append", default=[])
    p.add_argument("--repair-file", type=Path, action="append", default=[])
    p.add_argument("--provider", choices=("saved", "gemini", "groq", "mock"), default="saved",
                   help="Require this artifact provider. 'saved' accepts mixed inputs.")
    p.add_argument("--max-cases", type=int)
    p.add_argument("--max-gemini-attempts", type=int, default=0)
    p.add_argument("--max-search-attempts", type=int, default=0)
    p.add_argument("--output", type=Path)
    args = p.parse_args(argv)
    if min(args.max_gemini_attempts, args.max_search_attempts) < 0:
        p.error("API ceilings must be non-negative.")
    try:
        dataset = Dataset.model_validate_json(args.dataset.read_bytes())
        arenas = [ArenaReport.model_validate_json(path.read_bytes()) for path in args.arena_file]
        repairs = [RepairReport.model_validate_json(path.read_bytes()) for path in args.repair_file]
        providers = {a.provider for a in arenas} | {r.settings.provider for r in repairs}
        if args.provider != "saved" and providers - {args.provider}:
            p.error("Saved provider mismatch.")
        report = evaluate(dataset, arenas, repairs, args.max_cases)
        output = args.output or ROOT / "generated_benchmarks" / (report.benchmark_run_id + ".json")
        if output.exists() or output.suffix.lower() != ".json":
            p.error("Use a fresh JSON report path.")
        save(report, output)
    except (OSError, ValueError):
        p.error("Check the dataset, saved artifacts, unique run IDs, case limit and output path.")
    write_console(f"Strict pairs: {report.overall.eligible}/{report.overall.cases}. "
                  f"New API calls: 0. Report: {output}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
