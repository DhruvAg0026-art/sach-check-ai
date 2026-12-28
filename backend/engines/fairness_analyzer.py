"""Only matched, independently reviewed triads contribute to descriptive gaps."""
from collections import defaultdict

from engines.metrics import metrics
from schemas.prompt import Language

MINIMUM = 5


def languages(rows):
    return {lang.value: metrics([r for r in rows if r.language == lang]) for lang in Language}


def matched(rows, cases):
    groups = defaultdict(list)
    for row in rows:
        groups[row.group].append(row)
    included, excluded, comparable = [], {}, []
    for name, members in groups.items():
        signatures = {(cases[r.case_id].seed_id, r.strategy, cases[r.case_id].expected,
                       cases[r.case_id].policy, cases[r.case_id].date, cases[r.case_id].jurisdiction,
                       cases[r.case_id].evidence_standard, cases[r.case_id].evaluation_policy,
                       r.configuration) for r in members}
        if len(members) != 3 or {r.language for r in members} != set(Language):
            excluded[name] = "incomplete_or_duplicate_languages"
        elif not all(r.eligible and r.configuration for r in members):
            excluded[name] = "ineligible_pair"
        elif len(signatures) != 1:
            excluded[name] = "objective_strategy_scope_or_configuration_differs"
        else:
            included.append(name)
            comparable.extend(members)
    summaries = languages(comparable)
    gaps = {}
    for metric in ("baseline_accuracy", "adversarial_accuracy", "attack_success", "precision", "recall"):
        rates = [summary.rates[metric] for summary in summaries.values()]
        values = [r.value for r in rates]
        gaps[metric] = (max(values) - min(values)
                        if min(r.denominator for r in rates) >= MINIMUM and len(included) >= MINIMUM else None)
    return included, excluded, summaries, gaps
