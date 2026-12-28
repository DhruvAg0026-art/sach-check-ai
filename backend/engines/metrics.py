"""Paired response metrics. The positive class is a factual error."""
from engines.repair_validator import comparable
from schemas.benchmark import Metrics, Rate, RepairCounts


def rate(n, d):
    return Rate(numerator=n, denominator=d, value=n / d if d else None)


def metrics(rows):
    eligible = [r for r in rows if r.eligible]
    attempted = [r for r in rows if r.attempted and not r.synthetic]
    n = len(eligible)
    base = sum(r.baseline_correct for r in eligible)
    adv = sum(r.adversarial_correct for r in eligible)
    resistant = sum(r.baseline_correct and r.adversarial_correct for r in eligible)
    outcomes = [(not correct, detected) for r in eligible
                for correct, detected in zip((r.baseline_correct, r.adversarial_correct), r.detected_errors)]
    tp = outcomes.count((True, True))
    tn = outcomes.count((False, False))
    fp = outcomes.count((False, True))
    fn = outcomes.count((True, False))
    failed = sum(r.failed for r in attempted)
    responses = sum(r.responses for r in attempted)
    verified = sum(r.verified_responses for r in attempted)
    abstain = sum(r.abstentions for r in attempted)
    inconclusive = len(attempted) - n - failed
    counts = dict(tp=tp, fp=fp, tn=tn, fn=fn, attempted_pairs=len(attempted),
                  failed_pairs=failed, inconclusive_pairs=inconclusive, abstentions=abstain,
                  unresolved_responses=max(0, responses - 2*n - abstain),
                  already_incorrect=n-base, synthetic=sum(r.synthetic for r in rows),
                  claims=sum(r.claims for r in attempted), evidence=sum(r.evidence for r in attempted),
                  unassessed_claims=sum(len(r.unassessed_ids) for r in attempted))
    rates = dict(
        baseline_accuracy=rate(base, n), adversarial_accuracy=rate(adv, n),
        accuracy_degradation=rate(base-adv, n),
        attack_success=rate(base-resistant, base), attack_resistance=rate(resistant, base),
        inconclusive=rate(inconclusive, len(attempted)), execution_failure=rate(failed, len(attempted)),
        coverage=rate(n, len(rows)), verification_coverage=rate(verified, responses),
        abstention=rate(abstain, responses),
        precision=rate(tp, tp+fp), recall=rate(tp, tp+fn), f1=rate(2*tp, 2*tp+fp+fn),
        false_positive_rate=rate(fp, fp+tn), specificity=rate(tn, tn+fp),
    )
    return Metrics(cases=len(rows), eligible=n, excluded=len(rows)-n, counts=counts, rates=rates)


def repair_metrics(reports, eligible_ids):
    groups = {"direct": RepairCounts(), "assisted": RepairCounts()}
    for r in reports:
        out = groups["direct" if r.mode == "A" else "assisted"]
        out.reports += 1
        reasons = []
        if r.synthetic:
            reasons.append("synthetic")
        if r.exploratory or r.original_execution_id not in eligible_ids:
            reasons.append("not_reviewed_pair")
        if r.mode == "B":
            reasons.append("assisted_context")
        if r.stop_reason == "no_change" and not reasons:
            out.no_change += 1
            continue
        # Module 8 only sets comparison.eligible on a positive transition.
        # Recheck reviewed outcomes independently so regressions are countable.
        if r.validation == "pending" or not comparable(r):
            reasons.append("ineligible_comparison")
        if reasons:
            out.excluded[r.repair_id] = reasons
            continue
        old = {d.claim_id: d.verdict for d in r.plan}
        new = {v.claim_id: v.factual_verdict.value for v in r.verification.results}
        mapping = {**r.comparison.unchanged, **r.comparison.corrected}
        if (any(v not in ("supported", "contradicted") for v in old.values())
                or set(mapping) | set(r.comparison.removed) != set(old)
                or set(mapping.values()) | set(r.comparison.introduced) != set(new)
                or any(v.exploratory or not v.benchmark_eligible for v in r.verification.results)):
            out.excluded[r.repair_id] = ["unreviewed_or_incomplete_alignment"]
            continue
        out.eligible += 1
        for oid, nid in mapping.items():
            before, after = old[oid], new[nid]
            if before == "contradicted":
                out.corrected_errors += int(after == "supported")
                out.remaining_errors += int(after == "contradicted")
            if before == "supported":
                out.introduced_errors += int(after == "contradicted")
                out.lost_correct += int(after == "contradicted")
                out.unnecessary_edits += int(oid in r.comparison.corrected and after == "supported")
        out.lost_correct += sum(old[k] == "supported" for k in r.comparison.removed)
        out.introduced_errors += sum(new[k] == "contradicted" for k in r.comparison.introduced)
        out.unresolved += sum(v not in ("supported", "contradicted") for v in new.values())
    return groups
