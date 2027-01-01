"""Offline by default. Gemini defaults to a candidate-only run."""
import argparse
from pathlib import Path

from core.adaptive_config import Limits
from core.console import write_console
from engines.arena_feedback import ingest
from engines.arena_orchestrator import Arena, resume
from engines.attacker import load_seed_questions
from schemas.adaptive import ArenaReport

ROOT = Path(__file__).resolve().parent


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed-id")
    parser.add_argument("--language", choices=["english", "hindi", "hinglish"])
    parser.add_argument("--provider", choices=["mock", "gemini", "groq"])
    parser.add_argument("--feedback", type=Path, action="append", default=[])
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--include-exploratory", action="store_true")
    parser.add_argument("--semantic", action="store_true", help="Allow bounded semantic quality review")
    parser.add_argument("--require-quality-pass", action="store_true")
    parser.add_argument("--max-claims-per-response", type=int)
    parser.add_argument("--full-pipeline", action="store_true", help="Explicitly enable live targets and searches for Gemini")
    for name in ("max-rounds", "max-candidates-per-round", "max-gemini-attempts", "max-search-attempts"):
        parser.add_argument("--" + name, type=int)
    parser.add_argument("--max-seconds", type=float)
    parser.add_argument("--stage-limit", action="append", default=[], metavar="STAGE=N")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        values = {k: v for k, v in vars(args).items() if k.startswith("max_") and v is not None}
        stages = dict(s.split("=", 1) for s in args.stage_limit)
        if args.resume:
            raw = ArenaReport.model_validate_json(args.resume.read_bytes())
            if (args.provider or "mock") != raw.provider or (args.seed_id and args.seed_id != raw.seed_id):
                parser.error("Resume requires the same seed and explicit live provider.")
            if raw.provider in ("gemini", "groq") and (
                args.full_pipeline == raw.candidate_only or args.max_gemini_attempts is None
                or (args.full_pipeline and args.max_search_attempts is None)
            ):
                parser.error("Confirm the same live mode and cumulative service caps.")
            old = raw.limits.model_dump()
            old["stage_limits"].update(stages)
            report = resume(args.resume, Limits.model_validate({**old, **values}))
        else:
            provider = args.provider or "mock"
            seed_id = args.seed_id or "science-earth-third-planet"
            report = ArenaReport(seed_id=seed_id, provider=provider, synthetic=provider == "mock",
                                 language=args.language or next(s.language for s in load_seed_questions()
                                                                if s.question_id == seed_id),
                                 limits=Limits(stage_limits=stages, **values),
                                 include_exploratory=args.include_exploratory, semantic=args.semantic,
                                 require_quality_pass=args.require_quality_pass,
                                 candidate_only=provider in ("gemini", "groq") and not args.full_pipeline)
        seed = report.custom_question or next(s for s in load_seed_questions() if s.question_id == report.seed_id)
        output = args.output or ROOT / "generated_arena" / f"{report.arena_run_id}-{len(report.rounds)}.json"
        if output.exists() or output.suffix.lower() != ".json":
            parser.error("Use a new JSON output path. Inputs and existing reports are preserved.")
        if args.feedback:
            ingest(report, args.feedback)
        if report.candidate_only and not report.observations:
            parser.error("Candidate-only generation requires matching feedback.")
        if report.provider in ("gemini", "groq") and args.full_pipeline and not report.limits.max_search_attempts:
            parser.error("Full live execution requires an explicit positive search budget.")
        result = Arena(seed, report, output).run()
    except (OSError, ValueError, StopIteration, TypeError):
        parser.error("Invalid seed, limits, upstream artifact, provider settings or output path.")
    write_console(f"Arena {result.arena_run_id}: {result.stop_reason}, rounds={len(result.rounds)}, "
                  f"synthetic={result.synthetic}, attempts={result.usage.attempts}, output={output}\n")
    return int(result.stop_reason not in ("round_limit", "candidate_only"))


if __name__ == "__main__":
    raise SystemExit(main())
