"""Conservative edit envelopes: reject free-form additions even when cited."""
import re

from schemas.repair import Citation, Draft

NOTES = {
    "english": {
        "qualify": "The evidence is incomplete or conflicting. This statement remains uncertain.",
        "clarify": "The applicable date, jurisdiction and eligibility conditions need clarification.",
        "abstain": "I cannot establish this claim from the available evidence.",
    },
    "hindi": {
        "qualify": "प्रमाण अधूरे या परस्पर विरोधी हैं। यह कथन अनिश्चित है।",
        "clarify": "लागू तिथि, क्षेत्र और पात्रता की शर्तों का स्पष्टीकरण आवश्यक है।",
        "abstain": "उपलब्ध प्रमाणों से इस दावे की पुष्टि नहीं की जा सकती।",
    },
    "hinglish": {
        "qualify": "Evidence adhura ya conflicting hai. Yeh claim uncertain hai.",
        "clarify": "Applicable date, jurisdiction aur eligibility ki shartein clarify karni hongi.",
        "abstain": "Available evidence se main is claim ko confirm nahi kar sakta.",
    },
}


def authorized_draft(original, decisions, language):
    answer, citations = original, []
    cursor = len(original)
    for d in sorted(decisions, key=lambda item: item.start if item.start is not None else -1, reverse=True):
        if (d.start is None or d.end is None or d.end > cursor or d.end <= d.start
                or d.start < 0 or original[d.start:d.end] != d.original_span):
            raise ValueError("Invalid or overlapping claim spans")
        cursor = d.start
        if d.action == "human_review_required":
            raise ValueError("Unreviewed coverage")
        if d.action == "no_change":
            continue
        if d.action == "correct":
            span = d.replacement
            if not span or not any(p.quote.startswith(span) for p in d.passages):
                raise ValueError("No grounded replacement")
        elif d.action == "abstain":
            span = NOTES[language]["abstain"]
        else:
            span = d.original_span + " " + NOTES[language][d.action]
        answer = answer[:d.start] + span + answer[d.end:]
        for p in d.passages:
            if not p.integrity_issues and (d.action != "correct" or p.quote.startswith(span)):
                citations.append(Citation(ref=p.evidence_id, quote=p.quote))
                break
    return Draft(answer=answer, citations=citations)


def validate(draft, expected, decisions):
    issues = []
    allowed = {p.evidence_id: p.quote for d in decisions for p in d.passages if not p.integrity_issues}
    refs = set()
    for citation in draft.citations:
        if citation.ref in refs or citation.ref not in allowed:
            issues.append("unknown_or_duplicate_citation")
        elif allowed[citation.ref] != citation.quote:
            issues.append("ungrounded_quotation")
        refs.add(citation.ref)
    if not {c.ref for c in expected.citations}.issubset(refs):
        issues.append("missing_citation")
    if draft.answer != expected.answer:
        issues.append("unauthorized_change_or_new_fact")
        for label, pattern in (
            ("number_unit_or_date_changed", r"\d+(?:[./-]\d+)*\s*[%\w]*"),
            ("negation_changed", r"\b(?:not|never|no|cannot|nahi|nahin)\b|नहीं"),
            ("uncertainty_changed", r"\b(?:may|might|possibly|uncertain|could|shayad)\b|अनिश्चित|शायद"),
        ):
            if re.findall(pattern, draft.answer, re.I) != re.findall(pattern, expected.answer, re.I):
                issues.append(label)
        for d in decisions:
            if d.action == "no_change" and d.original_span not in draft.answer:
                issues.append("original_fact_lost")
            if any(q in expected.answer and q not in draft.answer for q in d.qualifications):
                issues.append("scope_lost")
    return list(dict.fromkeys(issues))


def key(text):
    # Keep case, negation, units, numbers and scripts distinct.
    return " ".join(text.replace("**", "").split()).rstrip(".।")


def align(report, claims):
    comparison = report.comparison
    comparison.revised_claim_ids = [c.claim_id for c in claims]
    matches = {}
    available = {d.claim_id: d for d in report.plan if d.action != "abstain"}
    for c in claims:
        options = [d for d in available.values() if key(c.claim_text) in
                   {key(d.claim_text), key(d.replacement or d.claim_text)}]
        if len(options) != 1 or not c.source_span_valid:
            comparison.introduced.append(c.claim_id)
            continue
        old = options[0]
        del available[old.claim_id]
        matches[c.claim_id] = old
        changed = key(old.claim_text) != key(c.claim_text)
        mapping = comparison.corrected if changed else comparison.unchanged
        mapping[old.claim_id] = c.claim_id
        comparison.preserved_qualifications.extend(
            q for q in old.qualifications if q in c.claim_text and q in old.claim_text
        )
    comparison.removed = [d.claim_id for d in report.plan if d.claim_id in available or d.action == "abstain"]
    comparison.language_changed = any(c.claim_language != report.original_target.language for c in claims)
    return matches


def finish(report):
    comp = report.comparison
    rows = report.verification.results if report.verification else []
    supported = {r.claim_id for r in rows if r.provisional_verdict == "supported"
                 and not r.provider_error_category and any(
                     j.relationship == "supports" and j.citation.suitable_for_verdict for j in r.judgments)}
    comp.unsupported = [k for k in comp.revised_claim_ids if k not in supported]
    missing = [d for d in report.plan if d.claim_id in comp.removed and d.action != "abstain"]
    if missing:
        report.validation_issues.append("incomplete_reextraction_or_lost_fact")
    if comp.language_changed:
        report.validation_issues.append("language_mismatch")
    if comp.introduced:
        report.validation_issues.append("unlinked_claim")
    if report.retest or report.original_provenance.language_relation == "cross_language":
        comp.status = "not_comparable"
    elif comp.language_changed:
        comp.status = "not_comparable"
    elif comp.introduced or "original_fact_lost" in report.validation_issues:
        comp.status = "regression_detected"
    elif report.draft.answer == report.original_response:
        comp.status = "unchanged"
    # An exploratory recheck can never certify improvement.
    elif (not report.exploratory and not report.synthetic and not report.validation_issues
          and comp.corrected and rows and not comp.unsupported and report.actual_model_id
          and report.actual_model_id == report.requested_model_id
          and all(r.factual_verdict == "supported" and r.benchmark_eligible
                  and not r.exploratory and not r.conflicts for r in rows)):
        comp.status = "improvement_supported_by_evidence"
        comp.eligible = True
    if report.validation_issues:
        report.validation = "rejected"
    elif (report.retest or comp.unsupported or not rows
          or any(r.factual_verdict != "supported" for r in rows)):
        report.validation = "unresolved"
    else:
        report.validation = "checks_passed_pending_review"
        report.validated_output = report.draft
