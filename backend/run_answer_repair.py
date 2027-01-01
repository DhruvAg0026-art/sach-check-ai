"""Run a single response repair or one evidence-assisted target retest."""
import argparse
from pathlib import Path

from core.adaptive_config import Limits, Usage
from core.console import write_console
from core.repair_config import RepairSettings
from engines.answer_repair import run_repair
from engines.claim_extractor import load_experiment
from engines.source_credibility import load_evidence_report
from engines.verifier import load_source_assessment_report
from schemas.adaptive import ArenaReport
from schemas.claim import ClaimExtractionReport
from schemas.repair import Inputs, uid
from schemas.verification import VerificationReport


def load_inputs(args):
    files = [args.target_file, args.claims_file, args.evidence_file, args.assessment_file, args.verification_file]
    if args.arena_file:
        if any(files):
            raise ValueError("Supply one input chain")
        arena = ArenaReport.model_validate_json(args.arena_file.read_bytes())
        traces = [arena.baseline, *(r.trace for r in arena.rounds)]
        trace, = [t for t in traces if t.target and t.target.execution_id == args.execution_id]
        if not all([trace.extraction, trace.retrieval, trace.assessment, trace.verification]):
            raise ValueError("Incomplete trace")
        return Inputs.model_validate({**trace.model_dump(mode="json"), "arena_run_id": arena.arena_run_id,
                                      "synthetic": arena.synthetic}), arena.usage, arena.limits
    if not all(files):
        raise ValueError("Supply Module 2–6 reports including the assessment file")
    experiment = load_experiment(args.target_file)
    target, = [t for t in experiment.executions if t.execution_id == args.execution_id]
    if target.experiment_id != experiment.experiment_id:
        raise ValueError("Experiment mismatch")
    return Inputs(
        target=target, extraction=ClaimExtractionReport.model_validate_json(args.claims_file.read_bytes()),
        retrieval=load_evidence_report(args.evidence_file),
        assessment=load_source_assessment_report(args.assessment_file),
        verification=VerificationReport.model_validate_json(args.verification_file.read_bytes()),
        synthetic=target.provider == "mock",
    ), Usage(), Limits()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("arena", "target", "claims", "evidence", "assessment", "verification"):
        parser.add_argument("--" + name + "-file", type=Path)
    parser.add_argument("--execution-id", required=True)
    parser.add_argument("--provider", choices=["mock", "gemini", "groq"])
    parser.add_argument("--mode", choices=["A", "B"], default="A", help="A: repair and evaluate. B: assisted target retest.")
    parser.add_argument("--include-exploratory", action="store_true")
    parser.add_argument("--max-gemini-attempts", type=int, default=0)
    parser.add_argument("--max-search-attempts", type=int, default=0,
                        help="Cumulative cap. Only linked saved evidence is used.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    output = args.output or Path(__file__).resolve().parent / "generated_repairs" / (uid() + ".json")
    try:
        data, usage, previous = load_inputs(args)
        settings = RepairSettings.from_env(args.provider)
        limits = Limits(max_gemini_attempts=args.max_gemini_attempts, max_search_attempts=args.max_search_attempts,
                        stage_limits=previous.stage_limits, max_seconds=previous.max_seconds)
        report = run_repair(data, settings, limits, output, mode=args.mode, usage=usage,
                            include_exploratory=args.include_exploratory)
    except (ValueError, OSError, TypeError):
        parser.error("Check report linkage, execution ID, mode, configuration and fresh JSON output path.")
    write_console(f"Repair {report.repair_id}: {report.stop_reason}, validation={report.validation}, "
                  f"comparison={report.comparison.status}, attempts={report.attempts}, output={output}\n")
    return int(report.stop_reason not in ("no_change", "evaluation_complete", "human_review_required")
               or report.validation == "rejected")


if __name__ == "__main__":
    raise SystemExit(main())
