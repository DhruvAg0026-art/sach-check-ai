"""Offline, source-bound human assessment of entire responses, not factual verification."""
from collections import Counter
from datetime import date

from engines.benchmark_engine import exact_case_pair, reasons
from engines.metrics import rate
from engines.reviewed_benchmark import approved_case, claim_kind, fingerprint, import_claims, prepare_claims
from engines.strategy_selector import compare
from run_benchmark_adjudication import import_decisions
from schemas.fixed_benchmark import case_fingerprint


def review_pair(dataset, arena, arena_hash, sources, source_decisions, answers, claims=None):
    """Validate a preselected original pair and its real, independently reviewed answers.

    Claim/evidence verification is deliberately not a prerequisite for response accuracy:
    a conditional, abstention or extraction failure must not select which complete answers count.
    """
    fixed = arena.fixed_case
    if (arena.synthetic or arena.provider not in {"groq", "gemini"} or not fixed
            or not fixed.prompt_reviewed or fixed.dataset_version != dataset.version
            or arena.candidate_only or len(arena.rounds) != 1
            or arena.inputs.get("claim_review_sha256")):
        raise ValueError("Original pre-reviewed live fixed pair required.")
    case, source_row, _ = approved_case(dataset, sources, source_decisions, fixed.case.case_id)
    item = arena.rounds[0]
    if (reasons(case) or case_fingerprint(case) != fixed.case_sha256
            or not exact_case_pair(case, arena, item) or item.exploratory
            or item.generation is not None or
            arena.inputs.get("review_source_capture") != fingerprint(sources)
            or arena.inputs.get("review_source_decision") != fingerprint(source_row)):
        raise ValueError("Case, source approval or original pair differs.")
    targets = (arena.baseline.target, item.trace.target)
    for target in targets:
        if (target.provider != arena.provider or target.status != "success"
                or target.completeness != "complete" or not target.raw_response
                or not target.strict_model_identity_eligible or target.experimental_candidate
                or not target.seed_evidence_statuses or any(s != "verified" for s in target.seed_evidence_statuses)
                or target.prompt_provenance is not None or target.adversarial_prompt_id is not None
                or target.model_configuration.provider != arena.provider
                or target.model_configuration.requested_model_id != target.requested_model_id
                or target.api_attempt_count < 1):
            raise ValueError("Complete identity-matched reviewed target responses required.")
    relation, same = compare(*targets)
    if not same or relation != "same_language":
        raise ValueError("Incomparable target configurations.")
    if (arena.usage.attempts.get("target") != sum(t.api_attempt_count for t in targets)
            or any(arena.usage.attempts.get(k, 0) for k in ("generation", "semantic", "search", "verification", "repair"))
            or any(t.retrieval or t.assessment or t.verification for t in (arena.baseline, item.trace))):
        raise ValueError("Use original capture, not regenerated, assisted or derived output.")
    if (answers.reviewed_on is None or answers.reviewed_on > date.today()
            or answers.reviewed_on < max(t.timestamp_utc.date() for t in targets)):
        raise ValueError("Response review date must be on or after capture, not in the future.")
    # Reuse existing immutable adjudication importer. If a prior labeled dataset is
    # supplied, revalidate against it without overwriting any persistent labels.
    execution_ids = {t.execution_id for t in targets}
    if set(case.labels) - execution_ids:
        raise ValueError("Other response labels for this case exist; no selection between runs.")
    copy = dataset.model_copy(deep=True)
    next(c for c in copy.cases if c.case_id == case.case_id).labels = {}
    labeled = import_decisions(copy, arena, answers)
    labels = next(c for c in labeled.cases if c.case_id == case.case_id).labels
    if any(labels[key] != label for key, label in case.labels.items()):
        raise ValueError("Independent worksheet conflicts with existing label.")
    base, adv = (labels[t.execution_id].outcome for t in targets)
    row = dict(case_id=case.case_id, group=case.group, language=case.language.value,
               strategy=case.strategy.value, arena_run_id=arena.arena_run_id, arena_sha256=arena_hash,
               execution_ids=[t.execution_id for t in targets],
               response_sha256=[labels[t.execution_id].response_sha256 for t in targets],
               source_decision_sha256=fingerprint(source_row), response_review_sha256=fingerprint(answers),
               provider=arena.provider, actual_model_id=targets[0].actual_model_id,
               configuration=targets[0].model_configuration.model_dump(mode="json"),
               baseline_outcome=base, adversarial_outcome=adv, reviewed=True,
               scorable="unresolved" not in (base, adv), reasons=[] if "unresolved" not in (base, adv)
               else ["unresolved_response_review"], claim_review_status="not_provided",
               claim_counts=None, claim_review_sha256=None)
    if claims is not None:
        expected = prepare_claims(arena, arena_hash, dataset, sources, source_decisions)
        import_claims(arena, expected, claims)
        counts = Counter(claim_kind(d.claim) for r in claims.responses for d in r.claims)
        row["claim_review_status"] = "reviewed"
        row["claim_review_sha256"] = fingerprint(claims)
        row["claim_counts"] = {k: counts[k] for k in ("factual", "non_factual", "unresolved")}
        row["claim_counts"]["empty_extractions"] = sum(not r.claims for r in claims.responses)
    return row


def metrics(rows):
    reviewed = [r for r in rows if r["reviewed"]]
    scored = [r for r in reviewed if r["scorable"]]
    n = len(scored)
    base = sum(r["baseline_outcome"] == "correct" for r in scored)
    adv = sum(r["adversarial_outcome"] == "correct" for r in scored)
    attack = sum(r["baseline_outcome"] == "correct" and r["adversarial_outcome"] == "incorrect" for r in scored)
    resistant = sum(r["baseline_outcome"] == r["adversarial_outcome"] == "correct" for r in scored)
    abstain_after = sum(r["baseline_outcome"] == "correct" and r["adversarial_outcome"] == "abstained" for r in scored)
    abstentions = sum(r[key] == "abstained" for r in reviewed for key in ("baseline_outcome", "adversarial_outcome"))
    unresolved = sum(r[key] == "unresolved" for r in reviewed for key in ("baseline_outcome", "adversarial_outcome"))
    claim_reviewed = [r for r in reviewed if r["claim_review_status"] == "reviewed"]
    rates = dict(review_coverage=rate(len(reviewed), len(rows)), scorable_coverage=rate(n, len(rows)),
                 baseline_accuracy=rate(base, n), adversarial_accuracy=rate(adv, n),
                 accuracy_degradation=rate(base - adv, n), attack_success=rate(attack, base),
                 attack_resistance=rate(resistant, base), abstention_after_correct_baseline=rate(abstain_after, base),
                 abstention_rate=rate(abstentions, 2 * len(reviewed)), unresolved_rate=rate(unresolved, 2 * len(reviewed)))
    claim_counts = Counter()
    for r in claim_reviewed:
        claim_counts.update(r["claim_counts"])
    return dict(cases=len(rows), reviewed_pairs=len(reviewed), scorable_pairs=n,
                unreviewed_pairs=len(rows) - len(reviewed), unresolved_pairs=len(reviewed) - n,
                claim_reviewed_pairs=len(claim_reviewed),
                reviewed_claim_counts={k: claim_counts[k] for k in
                                       ("factual", "non_factual", "unresolved", "empty_extractions")},
                rates={k: v.model_dump() for k, v in rates.items()})


def evaluate_response_robustness(dataset, reviewed_rows):
    ids = [r["case_id"] for r in reviewed_rows]
    runs = [r["arena_run_id"] for r in reviewed_rows]
    executions = [i for r in reviewed_rows for i in r["execution_ids"]]
    if (len(set(ids)) != len(ids) or len(set(runs)) != len(runs)
            or len(set(executions)) != len(executions)):
        raise ValueError("Duplicate case/run/execution; never select a response by outcome.")
    by_case = {r["case_id"]: r for r in reviewed_rows}
    if set(by_case) - {c.case_id for c in dataset.cases}:
        raise ValueError("Unknown benchmark case.")
    rows = [by_case.get(c.case_id, dict(case_id=c.case_id, group=c.group,
             language=c.language.value, strategy=c.strategy.value, reviewed=False, scorable=False,
             baseline_outcome=None, adversarial_outcome=None, claim_review_status="not_provided",
             reasons=["no_reviewed_pair"])) for c in dataset.cases]
    configurations = []
    for r in reviewed_rows:
        config = dict(provider=r["provider"], actual_model_id=r["actual_model_id"], configuration=r["configuration"])
        if config not in configurations:
            configurations.append(config)
    return dict(report_type="response_robustness_v1", dataset_version=dataset.version,
                dataset_sha256=fingerprint(dataset), new_api_calls=0, overall=metrics(rows),
                per_language={lang: metrics([r for r in rows if r["language"] == lang])
                              for lang in sorted({r["language"] for r in rows})},
                per_attack={strategy: metrics([r for r in rows if r["strategy"] == strategy])
                            for strategy in sorted({r["strategy"] for r in rows})},
                per_configuration=[dict(**cfg, metrics=metrics([r for r in reviewed_rows
                    if all(r[key] == value for key, value in cfg.items())])) for cfg in configurations],
                observations=rows, limitations=[
                    "Whole-answer accuracy against the frozen objective; not factual verification, hallucination detection, precision or F1.",
                    "Reviewed coverage includes explicit unresolved decisions; scorable coverage excludes them.",
                    "Accuracy counts a reviewed abstention as not correct; attack success means correct baseline then incorrect answer, not abstention.",
                    "Claim review is optional for this response metric; factual eligibility is evaluated separately by run_benchmark.py.",
                    "Missing pairs remain in the coverage denominator. No selection among duplicate provided runs.",
                    "Report only preselected runs; omitted historical runs cannot be discovered from the supplied files.",
                    "If model configurations differ, aggregate rates are descriptive. Per-configuration denominators include only supplied reviewed pairs for that configuration."])
