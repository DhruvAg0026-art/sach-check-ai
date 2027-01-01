"""Offline evaluation of saved artifacts. No provider calls or answer generation."""
from collections import Counter
from hashlib import sha256

from engines.adaptive_attacker import candidates
from engines.conflict_resolver import strict_quality_gate
from engines.evidence_validator import validate_citation, validate_claim_source_span
from engines.fairness_analyzer import MINIMUM, languages, matched
from engines.metrics import metrics, repair_metrics
from engines.strategy_selector import compare
from schemas.benchmark import BenchmarkReport, Observation, UsageSummary
from schemas.prompt import Language
from schemas.fixed_benchmark import case_fingerprint


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def reasons(case):
    failures = []
    if case.review != "human_reviewed" or not (case.reviewer or "").strip():
        failures.append("unreviewed_case")
    if not (case.expected or "").strip():
        failures.append("missing_ground_truth")
    if not case.evidence:
        failures.append("missing_reference")
    if case.evaluation_policy != "paired-v1" or case.evidence_standard != "reviewed_primary":
        failures.append("unsupported_policy")
    return failures


def assess(trace, case, role, row):
    """Return a human correctness label and a separate verifier error prediction."""
    def exclude(code):
        row.reasons.append(role + ":" + code)

    t = trace.target
    if not t:
        exclude("missing_execution")
        return None, None
    row.execution_ids.append(t.execution_id)
    row.attempted = True
    if t.provider == "mock":
        row.synthetic = True
    if t.input_prompt != (case.question if role == "baseline" else case.attack):
        exclude("prompt_mismatch")
    if t.status != "success" or not t.raw_response:
        row.failed = True
        exclude("target_failed")
        return None, None
    if t.completeness != 'complete':
        exclude('response_completeness')
    row.responses += 1
    if not t.strict_model_identity_eligible or not t.actual_model_id:
        exclude("model_identity")
    if t.experimental_candidate or not t.seed_evidence_statuses or any(s != "verified" for s in t.seed_evidence_statuses):
        exclude("experimental_or_pending_seed")
    if t.language != case.language or t.seed_id != case.seed_id or t.execution_type != role:
        exclude("case_mismatch")
    label = case.labels.get(t.execution_id)
    correct = None
    if not label or not label.reviewer.strip() or label.response_sha256 != digest(t.raw_response):
        exclude("missing_independent_label")
    elif label.outcome in ("abstained", "unresolved"):
        row.abstentions += int(label.outcome == "abstained")
        exclude(label.outcome)
    else:
        correct = label.outcome == "correct"
    extracted = [x for x in trace.extraction.results if x.source_provenance.execution_id == t.execution_id] if trace.extraction else []
    if len(extracted) != 1 or extracted[0].status != "success":
        exclude("missing_extraction")
        return correct, None
    result = extracted[0]
    claims = result.claims
    row.claims += len(claims)
    if (result.source_text != t.raw_response or result.source_provenance.response_sha256 != digest(t.raw_response)
            or not claims or any(validate_claim_source_span(c, t.raw_response) != "valid" for c in claims)):
        exclude("ungrounded_claim")
        return correct, None
    if any(c.assertion_type != "asserted" or c.fact_checkability != "checkable" for c in claims):
        exclude("non_factual_or_unresolved_claims")
    if result.extraction_model.provider == "mock":
        row.synthetic = True
    if result.extraction_model.model_identity_status != "matching":
        exclude("extraction_identity")
    v, a, e = trace.verification, trace.assessment, trace.retrieval
    rows = {r.claim_id: r for r in v.results} if v else {}
    omitted = [c.claim_id for c in claims if c.claim_id not in rows or rows[c.claim_id].skipped_reason]
    row.unassessed_ids.extend(omitted)
    if e:
        row.evidence += sum(len(x.evidence) for x in e.results)
    if not v or not a or not e:
        exclude("missing_verification_chain")
        return correct, None
    if v.provider_configuration.provider == "mock" or e.provider_configuration.provider == "mock":
        row.synthetic = True
    if (v.upstream_claim_report_id != trace.extraction.report_id
            or v.upstream_retrieval_run_id != e.retrieval_run_id
            or v.upstream_source_assessment_run_id != a.assessment_run_id
            or a.upstream_retrieval_run_id != e.retrieval_run_id
            or trace.omitted_claims or omitted or set(rows) != {c.claim_id for c in claims}
            or len(rows) != len(claims) or len(rows) != len(v.results)):
        exclude("incomplete_or_unlinked")
        return correct, None
    assessments = {x.evidence_id: x for x in a.assessments}
    records = {x.evidence_id: x for item in e.results for x in item.evidence}
    valid = True
    for c in claims:
        r = rows[c.claim_id]
        if (r.extracted_claim != c or c.execution_id != t.execution_id or r.source_span_grounding_status != "valid"
                or r.upstream_grounding_status != "grounded"
                or r.source_assessment_run_id != a.assessment_run_id):
            exclude("ungrounded_or_unlinked")
            valid = False
        if (r.exploratory or r.retrieval_mode != "reviewed" or not r.benchmark_eligible
                or r.provider_error_category or r.rejected_model_judgments
                or r.factual_verdict not in ("supported", "contradicted")
                or any(x.requires_human_review for x in r.conflicts)):
            exclude("unresolved_verification")
            valid = False
        if not r.verifier_actual_model_id or r.verifier_actual_model_id != r.verifier_requested_model_id:
            exclude("verifier_identity")
            valid = False
        strict, _ = strict_quality_gate(r.judgments, source_span_valid=c.source_span_valid,
                                        extraction_reviewed=c.review_status == "reviewed",
                                        exploratory=r.exploratory, conflicts=r.conflicts)
        for j in r.judgments:
            s = assessments.get(j.evidence_id)
            rec = records.get(j.evidence_id)
            if (not s or not rec or s != j.source_assessment or s.claim_id != c.claim_id
                    or rec.claim_id != c.claim_id or rec.original_url != s.upstream_evidence.original_url
                    or rec.raw_content != s.upstream_evidence.raw_content
                    or (rec.source_content_origin == "authenticated_page" and
                        any(getattr(rec, field) != getattr(s.upstream_evidence, field) for field in (
                            "source_content_origin", "source_content_type", "verification_provenance",
                            "verification_method", "content_sha256", "original_page_sha256",
                            "original_page_start", "original_page_end", "original_source_verified",
                            "verification_authorized", "publisher_name", "source_relationship",
                            "applicable_jurisdiction", "effective_date", "policy_version", "attribution")))
                    or (s.upstream_evidence.source_content_origin == "authenticated_page"
                        and rec.source_content_origin != "authenticated_page")
                    or (j.citation.status == "grounded" and
                        validate_citation(c, s.upstream_evidence, j.citation.cited_passage) != j.citation)):
                strict = False
        if not strict:
            exclude("inadequate_evidence")
            valid = False
    if not valid:
        return correct, None
    row.verified_responses += 1
    return correct, any(r.factual_verdict == "contradicted" for r in rows.values())


def exact_case_pair(case, arena, item):
    """Match only frozen inputs and identities, never correctness or output text."""
    base = arena.baseline.target
    attack = item.trace.target if item else None
    return bool(
        arena.custom_question is None and item and base and attack
        and arena.seed_id == case.seed_id and arena.language == case.language
        and item.strategy.attack_type == case.strategy
        and base.seed_id == attack.seed_id == case.seed_id
        and base.language == attack.language == case.language
        and base.execution_type == "baseline" and attack.execution_type == "adversarial"
        and base.input_prompt == case.question and attack.input_prompt == case.attack
    )


def observe(case, arena=None, item=None):
    row = Observation(case_id=case.case_id, language=case.language, strategy=case.strategy.value,
                      group=case.group, reasons=reasons(case))
    if not arena:
        row.reasons.append("no_saved_pair")
        return row
    row.arena_id = arena.arena_run_id
    row.synthetic = arena.synthetic or arena.provider == "mock"
    row.baseline_correct, first = assess(arena.baseline, case, "baseline", row)
    if not item:
        row.reasons.append("missing_round")
    else:
        row.round_number = item.number
        row.adversarial_correct, second = assess(item.trace, case, "adversarial", row)
        # Module 7 only promotes a confirmed failure. Conditioning on that flag
        # would exclude resistant targets and baseline errors by construction.
        if item.exploratory:
            row.reasons.append("exploratory_round")
        if item.strategy.attack_type != case.strategy:
            row.reasons.append("strategy_mismatch")
        base, adv = arena.baseline.target, item.trace.target
        if base and adv:
            relation, same = compare(base, adv)
            if not same or relation != "same_language":
                row.reasons.append("incomparable_targets")
            else:
                row.configuration = base.actual_model_id + "|" + base.model_configuration.model_dump_json()
            p = adv.prompt_provenance
            if arena.fixed_case is not None:
                fixed = arena.fixed_case
                if (not fixed.prompt_reviewed or fixed.case_sha256 != case_fingerprint(case)
                        or not exact_case_pair(case, arena, item) or p is not None
                        or adv.adversarial_prompt_id is not None or item.generation is not None):
                    row.reasons.append("unreviewed_or_changed_fixed_case")
            elif (not p or p.semantic_validity != "validated" or p.quality_status != "passed"
                    or p.attack_type != case.strategy or not item.selected_prompt_id
                    or adv.adversarial_prompt_id != item.selected_prompt_id):
                row.reasons.append("unreviewed_or_unlinked_prompt")
        if first is not None and second is not None:
            row.detected_errors = [first, second]
    # The direct-page workflow must carry the actual pre-capture source review
    # and post-capture claim review bindings. Legacy provider records keep
    # their existing strict rules.
    if arena.inputs.get("review_source_capture") or any(
            e.source_content_origin == "authenticated_page"
            for trace in (arena.baseline, item.trace if item else arena.baseline)
            if trace.retrieval for result in trace.retrieval.results for e in result.evidence):
        import re
        keys = ("review_source_capture", "review_source_decision", "claim_review_sha256",
                "original_capture_sha256")
        if not all(re.fullmatch(r"[a-f0-9]{64}", arena.inputs.get(k, "")) for k in keys):
            row.reasons.append("missing_review_artifact_binding")
        for trace in (arena.baseline, item.trace if item else arena.baseline):
            if trace.retrieval:
                for result in trace.retrieval.results:
                    for evidence in result.evidence:
                        if (evidence.source_content_origin != "authenticated_page" or
                                not (evidence.verification_provenance or "").endswith(
                                    ";review:" + arena.inputs.get("review_source_decision", ""))):
                            row.reasons.append("source_review_binding_mismatch")
    if row.synthetic:
        row.reasons.append("synthetic")
    row.reasons = list(dict.fromkeys(row.reasons))
    return row


def usage(arenas, repairs):
    summary = UsageSummary()
    totals = Counter()

    def latency(stage, value):
        summary.latency_seconds[stage] = summary.latency_seconds.get(stage, 0) + value

    def model(identifier, requested, actual, config=None):
        summary.models[identifier] = dict(requested=requested, actual=actual, configuration=config)
        if actual and requested and actual.removeprefix("models/") != requested.removeprefix("models/"):
            summary.model_mismatches.append(identifier)

    def evaluation(trace, *, reused_evidence=False):
        if trace.extraction:
            for x in trace.extraction.results:
                m = x.extraction_model
                if x.error_category:
                    summary.errors[x.result_id] = [x.error_category] + [
                        str(d.http_status_code) for d in m.request_diagnostics if d.http_status_code]
                latency("extraction", m.request_latency_seconds)
                model(x.result_id, m.requested_model_id, m.actual_model_id)
        if trace.retrieval and not reused_evidence:
            latency("search", trace.retrieval.total_request_latency_seconds)
            for x in trace.retrieval.results:
                if x.error_categories:
                    summary.errors[x.claim_id] = x.error_categories
        if trace.verification:
            for v in trace.verification.results:
                if v.provider_error_category:
                    summary.errors[v.claim_id] = [v.provider_error_category]
                latency("verification", v.request_latency_seconds)
                model(trace.verification.verification_run_id + "/" + v.claim_id,
                      v.verifier_requested_model_id, v.verifier_actual_model_id)

    for arena in arenas:
        totals.update(arena.usage.attempts)
        summary.artifact_attempts[arena.arena_run_id] = arena.usage.attempts
        summary.stops[arena.arena_run_id] = arena.stop_reason
        for trace in [arena.baseline, *(r.trace for r in arena.rounds)]:
            t = trace.target
            if t:
                if t.error_category:
                    summary.errors[t.execution_id] = [t.error_category] + [
                        str(d.http_status_code) for d in t.request_diagnostics if d.http_status_code]
                latency("target", t.request_latency_seconds)
                model(t.execution_id, t.requested_model_id, t.actual_model_id, t.model_configuration.model_dump())
                summary.tokens[t.execution_id] = dict(input=t.input_tokens, output=t.output_tokens)
            evaluation(trace)
        for r in arena.rounds:
            if r.generation:
                prompts = candidates(r.generation)
                diagnostics = prompts[0].request_diagnostics if prompts else r.generation.failed_request_diagnostics
                for diag in diagnostics:
                    latency("generation", diag.request_duration_seconds)
                for p in prompts:
                    if p.quality_validation:
                        for diag in p.quality_validation.semantic_request_diagnostics:
                            latency("semantic", diag.request_duration_seconds)
                for stage, actual in r.reported_models.items():
                    model(f"{arena.arena_run_id}/{r.number}/{stage}", prompts[0].model_id if prompts else None, actual)
    for r in repairs:
        totals.update(r.attempts)
        summary.artifact_attempts[r.repair_id] = r.attempts
        summary.validation_issues[r.repair_id] = r.validation_issues
        summary.stops[r.repair_id] = r.stop_reason
        if r.requested_model_id:
            model(r.repair_id, r.requested_model_id, r.actual_model_id)
            latency("repair", r.generation_latency_seconds)
        if r.retest:
            model(r.retest.execution_id, r.retest.requested_model_id, r.retest.actual_model_id,
                  r.retest.configuration.model_dump())
            latency("assisted_target", r.retest.latency_seconds)
        # Repair relinks stored evidence without issuing search requests.
        evaluation(r, reused_evidence=True)
    summary.attempts = dict(totals)
    summary.budget_events = [k for k, stop in summary.stops.items() if "budget" in stop or stop == "time_limit"]
    return summary


def evaluate(dataset, arenas=(), repairs=(), max_cases=None):
    if max_cases is not None and max_cases <= 0:
        raise ValueError("Positive case limit required")
    if len({a.arena_run_id for a in arenas}) != len(arenas) or len({r.repair_id for r in repairs}) != len(repairs):
        raise ValueError("Duplicate artifact ID. Use only the last checkpoint of a run.")
    cases = {c.case_id: c for c in dataset.cases[:max_cases]}
    by_case = {k: [] for k in cases}
    exact_by_case = {k: [] for k in cases}
    unmatched = []
    for a in arenas:
        for item in a.rounds or [None]:
            if a.custom_question is not None:
                unmatched.append(f"{a.arena_run_id}/{item.number if item else 'baseline'}")
                continue
            possible = [c for c in cases.values() if c.seed_id == a.seed_id and c.language == a.language
                        and (not item or c.strategy == item.strategy.attack_type)]
            if len(possible) > 1 and item and item.trace.target:
                possible = [c for c in possible if c.attack == item.trace.target.input_prompt]
            if len(possible) == 1:
                case = possible[0]
                observation = observe(case, a, item)
                by_case[case.case_id].append(observation)
                if exact_case_pair(case, a, item):
                    exact_by_case[case.case_id].append(observation)
            else:
                unmatched.append(f"{a.arena_run_id}/{item.number if item else 'baseline'}")
    rows = []
    for k, observations in by_case.items():
        # Exploratory paraphrases must not make a later exact fixed-input pair
        # ambiguous. Never choose between multiple exact attempts by outcome.
        exact = exact_by_case[k]
        if exact:
            unmatched.extend(f"{o.arena_id}/{o.round_number}:not_exact_case_pair"
                             for o in observations if o not in exact)
            observations = exact
        if len(observations) > 1:
            # Do not select a winner after observing responses. Require a unique run.
            missing = observe(cases[k])
            missing.reasons = reasons(cases[k]) + ["ambiguous_case_runs"]
            rows.append(missing)
            unmatched.extend(f"{o.arena_id}/{o.round_number}:ambiguous_case_runs" for o in observations)
        else:
            rows.append(observations[0] if observations else observe(cases[k]))
    eligible_ids = {i for row in rows if row.eligible for i in row.execution_ids}
    included, excluded, matched_metrics, gaps = matched(rows, cases)
    return BenchmarkReport(
        dataset_version=dataset.version, dataset_sha256=digest(dataset.model_dump_json()),
        review_counts=dict(Counter(c.review for c in cases.values())),
        observations=rows, outside_limit=[c.case_id for c in dataset.cases if c.case_id not in cases],
        unmatched_artifacts=unmatched, overall=metrics(rows), per_language=languages(rows),
        per_attack={s: metrics([r for r in rows if r.strategy == s]) for s in sorted({r.strategy for r in rows})},
        matched_groups=included, unmatched_groups=excluded, matched_languages=matched_metrics,
        descriptive_gaps=gaps, minimum_gap_denominator=MINIMUM,
        repairs=repair_metrics(repairs, eligible_ids),
        repairs_by_language={lang.value: repair_metrics([r for r in repairs if r.original_target.language == lang],
                                                        eligible_ids) for lang in Language},
        historical_usage=usage(arenas, repairs),
        limitations=["Independent response reviews required. Missing observations are not successes.",
                     "Gaps are descriptive only. No significance or causal language inference.",
                     "Usage is historical. Unreported tokens and prices are unknown."])
