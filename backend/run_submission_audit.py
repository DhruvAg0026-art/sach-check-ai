"""Read saved reports and prepare review tasks without making external requests."""
import argparse
import json
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from core.adaptive_config import StopArena
from core.console import write_console
from engines.arena_pipeline import check_verification
from engines.benchmark_engine import digest, evaluate, exact_case_pair
from schemas.adaptive import ArenaReport
from schemas.benchmark import Dataset

ROOT = Path(__file__).resolve().parent


def trace_status(trace, cap):
    target = trace.target
    if not target:
        return {"status": "not_executed"}
    synthetic_stage = (target.provider == "mock"
                       or bool(trace.extraction and any(
                           row.extraction_model.provider == "mock" for row in trace.extraction.results))
                       or bool(trace.retrieval and trace.retrieval.provider_configuration.provider == "mock")
                       or bool(trace.verification and trace.verification.provider_configuration.provider == "mock"))
    status = {
        "synthetic_stage": synthetic_stage,
        "status": target.status.value,
        "completeness": target.completeness,
        "requested_model": target.requested_model_id,
        "actual_model": target.actual_model_id,
        "model_identity": target.model_identity_status.value,
        "finish_reason": target.finish_reason,
        "pipeline_complete": False,
        "all_claims_covered": False,
        "factual_verdicts": dict(Counter(
            r.factual_verdict.value for r in trace.verification.results
        )) if trace.verification else {},
    }
    if target.status != "success" or not target.raw_response or target.completeness == "incomplete":
        return status
    try:
        check_verification(trace, cap)
    except StopArena:
        return status
    status["pipeline_complete"] = True
    status["all_claims_covered"] = not trace.omitted_claims
    return status


def review_task(case):
    return {
        "case_id": case.case_id,
        "group": case.group,
        "language": case.language.value,
        "baseline": case.question,
        "adversarial": case.attack,
        "strategy": case.strategy.value,
        "proposed_answer": case.expected,
        "proposed_references": [str(url) for url in case.evidence],
        "date": case.date.isoformat() if case.date else None,
        "policy": case.policy,
        "jurisdiction": case.jurisdiction,
        "current_case_review": case.review,
        "source_review_to_complete": {
            "decision": None, "reviewer": None, "review_date": None,
            "final_url": None, "access_date": None, "publisher": None,
            "page_version": None, "exact_passage": None, "passage_location": None,
            "rationale": None, "multilingual_equivalence": None,
        },
        "exact_response_pairs_for_review": [],
    }


def response_task(target):
    return {
        "execution_id": target.execution_id,
        "response_sha256": digest(target.raw_response),
        "requested_model": target.requested_model_id,
        "actual_model": target.actual_model_id,
        "human_outcome": None,
        "human_reviewer": None,
    }


def build_audit(dataset, paths, selected_paths=()):
    """Inventory snapshots separately; score only explicitly selected artifacts."""
    tasks = {c.case_id: review_task(c) for c in dataset.cases}
    inventory, invalid = [], []
    selected_paths = {p.resolve() for p in selected_paths}
    selected = []
    for path in sorted(set(p.resolve() for p in paths) | selected_paths):
        try:
            arena = ArenaReport.model_validate_json(path.read_bytes())
        except (OSError, ValidationError):
            invalid.append(path.name)
            if path in selected_paths:
                raise ValueError("Selected arena report is unreadable or incompatible.")
            continue
        if path in selected_paths:
            selected.append(arena)
        mock = arena.synthetic or arena.provider == "mock"
        cap = arena.limits.max_claims_per_response
        base = trace_status(arena.baseline, cap)
        row = {
            "file": path.name, "run_id": arena.arena_run_id,
            "provider": arena.provider, "synthetic": mock,
            "custom": arena.custom_question is not None,
            "fixed_case_id": arena.fixed_case.case.case_id if arena.fixed_case else None,
            "fixed_case_sha256": arena.fixed_case.case_sha256 if arena.fixed_case else None,
            "stop_reason": arena.stop_reason,
            "historical_attempts": arena.usage.attempts,
            "baseline": base, "rounds": [], "complete_live_pair": False,
        }
        for item in arena.rounds:
            adv = trace_status(item.trace, cap)
            complete = bool(
                not mock and not arena.candidate_only
                and base.get("pipeline_complete") and adv.get("pipeline_complete")
                and base.get("completeness") == adv.get("completeness") == "complete"
                and not base.get("synthetic_stage") and not adv.get("synthetic_stage")
            )
            row["complete_live_pair"] |= complete
            row["rounds"].append({
                "number": item.number, "outcome": item.outcome,
                "adversarial": adv, "complete_live_pair": complete,
            })
            # Review tasks are candidates only. No label, approval or
            # benchmark eligibility is created by this script.
            if mock or arena.candidate_only:
                continue
            for case in dataset.cases:
                if not exact_case_pair(case, arena, item):
                    continue
                targets = (arena.baseline.target, item.trace.target)
                if not all(t.provider != "mock" and t.status == "success"
                           and t.completeness == "complete" and t.raw_response
                           for t in targets):
                    continue
                tasks[case.case_id]["exact_response_pairs_for_review"].append({
                    "file": path.name, "arena_run_id": arena.arena_run_id,
                    "round": item.number, "baseline": response_task(targets[0]),
                    "adversarial": response_task(targets[1]),
                })
        inventory.append(row)

    report = evaluate(dataset, selected)
    counts = Counter(row["run_id"] for row in inventory)
    return {
        "dataset_version": dataset.version,
        "dataset_sha256": report.dataset_sha256,
        "new_external_api_attempts": 0,
        "snapshots": inventory,
        "unreadable_snapshots": invalid,
        "duplicate_run_ids": sorted(k for k, n in counts.items() if n > 1),
        "unique_live_runs_with_complete_pair": len({
            r["run_id"] for r in inventory if r["complete_live_pair"]
        }),
        "inventory_note": "Snapshot counts are not experiment counts. Pipeline completion is operational, not factual correctness.",
        "selected_benchmark": report.model_dump(mode="json"),
        "review_tasks": list(tasks.values()),
        "human_review_note": "No new approval or independent label created. Review exact responses in the original local reports.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "data/benchmark_cases.json")
    parser.add_argument("--arena-dir", type=Path, default=ROOT / "generated_arena")
    parser.add_argument("--score-arena", type=Path, action="append", default=[],
                        help="Explicitly preselect a saved artifact for strict scoring; repeatable.")
    parser.add_argument("--output", type=Path, required=True,
                        help="Fresh private JSON file; use generated_submission/ by default.")
    args = parser.parse_args(argv)
    if args.output.suffix.lower() != ".json" or args.output.exists():
        parser.error("Use a fresh JSON output path.")
    try:
        data = Dataset.model_validate_json(args.dataset.read_bytes())
        result = build_audit(data, args.arena_dir.glob("*.json"), args.score_arena)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive creation protects every existing artifact.
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except (OSError, ValueError, ValidationError):
        parser.error("Check dataset, selected report IDs and output; existing files were not overwritten.")
    overall = result["selected_benchmark"]["overall"]
    write_console(f"Snapshots: {len(result['snapshots'])}; "
                  f"complete live pairs (unique runs): {result['unique_live_runs_with_complete_pair']}; "
                  f"strict pairs: {overall['eligible']}/{overall['cases']}. New API calls: 0.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
