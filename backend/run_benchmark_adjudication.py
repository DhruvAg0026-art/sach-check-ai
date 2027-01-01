"""Prepare and import explicit human response decisions. Offline, no auto labels."""
import argparse
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from core.console import write_console
from engines.benchmark_engine import digest, exact_case_pair
from schemas.adaptive import ArenaReport
from schemas.benchmark import Dataset, HumanLabel
from schemas.fixed_benchmark import case_fingerprint

ROOT = Path(__file__).resolve().parent
Outcome = Literal["correct", "incorrect", "abstained", "unresolved"]


class ResponseDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    execution_id: str
    input_prompt: str
    response_text: str
    response_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    outcome: Outcome | None = None
    rationale: str | None = None


class Worksheet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str
    case_sha256: str
    arena_run_id: str
    baseline: ResponseDecision
    adversarial: ResponseDecision
    reviewer: str | None = None
    reviewed_on: date | None = None
    independent_human_review: bool = False


def prepare(dataset, arena):
    fixed = arena.fixed_case
    if (arena.synthetic or arena.provider not in {"gemini", "groq"} or fixed is None
            or not fixed.prompt_reviewed or len(arena.rounds) != 1):
        raise ValueError("Adjudication requires a live, pre-reviewed fixed case.")
    case = next((c for c in dataset.cases if c.case_id == fixed.case.case_id), None)
    item = arena.rounds[0]
    if (case is None or case_fingerprint(case) != fixed.case_sha256
            or not exact_case_pair(case, arena, item)
            or not fixed.prompt_reviewed):
        raise ValueError("Case scope or reviewed input has changed.")
    baseline, attack = arena.baseline.target, item.trace.target
    def decision(target):
        if (target.provider != arena.provider or target.status != "success"
                or target.completeness != "complete" or not target.raw_response):
            raise ValueError("Both full live responses are required.")
        return ResponseDecision(execution_id=target.execution_id, input_prompt=target.input_prompt,
                                response_text=target.raw_response, response_sha256=digest(target.raw_response))
    if baseline.execution_id == attack.execution_id:
        raise ValueError("Two distinct executions required.")
    return Worksheet(case_id=case.case_id, case_sha256=fixed.case_sha256,
                     arena_run_id=arena.arena_run_id, baseline=decision(baseline),
                     adversarial=decision(attack))


def import_decisions(dataset, arena, decisions):
    expected = prepare(dataset, arena)
    if (not decisions.independent_human_review or not (decisions.reviewer or "").strip()
            or decisions.reviewed_on is None):
        raise ValueError("Human reviewer, date and independent review declaration required.")
    if (decisions.case_id, decisions.case_sha256, decisions.arena_run_id) != (
            expected.case_id, expected.case_sha256, expected.arena_run_id):
        raise ValueError("Worksheet is not bound to this case and report.")
    updated = dataset.model_copy(deep=True)
    case = next(c for c in updated.cases if c.case_id == expected.case_id)
    for given, source in ((decisions.baseline, expected.baseline),
                          (decisions.adversarial, expected.adversarial)):
        if given.model_dump(exclude={"outcome", "rationale"}) != source.model_dump(exclude={"outcome", "rationale"}):
            raise ValueError("Response identity, prompts or raw response text have changed.")
        if given.outcome is None or not (given.rationale or "").strip():
            raise ValueError("A real decision and rationale are required for both responses.")
        if source.execution_id in case.labels:
            raise ValueError("Existing response labels are not overwritten.")
        case.labels[source.execution_id] = HumanLabel(
            reviewer=decisions.reviewer.strip(), source="independent_human",
            response_sha256=source.response_sha256, outcome=given.outcome)
    return updated


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, default=ROOT / "data/benchmark_cases.json")
    p.add_argument("--arena-file", type=Path, required=True)
    p.add_argument("--decisions", type=Path,
                   help="Filled private worksheet; omit to produce a blank worksheet.")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    if args.output.exists() or args.output.suffix.lower() != ".json":
        p.error("Use a new private JSON output path.")
    try:
        data = Dataset.model_validate_json(args.dataset.read_bytes())
        arena = ArenaReport.model_validate_json(args.arena_file.read_bytes())
        result = (import_decisions(data, arena, Worksheet.model_validate_json(args.decisions.read_bytes()))
                  if args.decisions else prepare(data, arena))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(result.model_dump_json(indent=2))
            stream.write("\n")
    except (OSError, ValueError):
        p.error("Check frozen review status, complete responses, independent decisions and fresh output path.")
    write_console("Private review output saved. No provider calls or automatic approval.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
