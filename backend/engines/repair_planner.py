"""Plan edits only after joining and re-grounding the immutable upstream records."""
import hashlib
import re

from engines.conflict_resolver import strict_quality_gate
from engines.evidence_validator import validate_citation, validate_claim_source_span
from schemas.repair import Decision, Inputs, Passage


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def indexed(rows, key):
    result = {getattr(row, key): row for row in rows}
    if len(result) != len(rows):
        raise ValueError("Duplicate upstream ID")
    return result


def source_claims(data: Inputs):
    t, v = data.target, data.verification
    if t.status != "success" or not t.raw_response:
        raise ValueError("No successful target response")
    if (v.upstream_claim_report_id not in (None, data.extraction.report_id)
            or v.upstream_retrieval_run_id != data.retrieval.retrieval_run_id
            or v.upstream_source_assessment_run_id != data.assessment.assessment_run_id
            or data.assessment.upstream_retrieval_run_id != data.retrieval.retrieval_run_id):
        raise ValueError("Unrelated upstream reports")
    matches = [r for r in data.extraction.results if r.source_provenance.execution_id == t.execution_id]
    if len(matches) != 1:
        raise ValueError("Ambiguous extraction")
    row = matches[0]
    if (row.status != "success" or row.source_text != t.raw_response
            or row.source_provenance.response_sha256 != digest(t.raw_response)
            or row.question_context not in (None, t.input_prompt)
            or row.source_provenance.target_actual_model_id not in (None, t.actual_model_id)
            or row.source_provenance.target_requested_model_id not in (None, t.requested_model_id)
            or row.source_provenance.response_language not in (None, t.language)
            or row.source_provenance.experiment_id != t.experiment_id):
        raise ValueError("Original response mismatch")
    for claim in row.claims:
        if claim.execution_id != t.execution_id or claim.experiment_id != t.experiment_id:
            raise ValueError("Claim execution mismatch")
    return indexed(row.claims, "claim_id")


def grounded(claim, row, records, assessments, data):
    passages = []
    indexed(row.judgments, "evidence_id")
    for j in row.judgments:
        source = assessments.get(j.evidence_id)
        e = records.get(j.evidence_id)
        if (not source or not e or j.source_assessment != source
                or source.claim_id != claim.claim_id or e.claim_id != claim.claim_id
                or e.retrieval_run_id != data.retrieval.retrieval_run_id
                or source.retrieval_run_id != e.retrieval_run_id or source.upstream_evidence != e):
            raise ValueError("Evidence chain mismatch")
        if not j.citation.cited_passage:
            if j.citation.status == "grounded":
                raise ValueError("Empty citation")
            continue
        checked = validate_citation(claim, e, j.citation.cited_passage)
        if checked != j.citation:
            raise ValueError("Citation does not match source")
        if checked.status == "grounded" and j.relationship in ("supports", "contradicts", "partially_supports"):
            passages.append(Passage(
                evidence_id=e.evidence_id, url=e.original_url, quote=checked.cited_passage,
                start=checked.source_start_offset, end=checked.source_end_offset,
                content_type=checked.source_content_type, content_sha256=checked.source_content_sha256,
                relationship=j.relationship, integrity_issues=checked.integrity_issues,
                jurisdiction=e.applicable_jurisdiction, effective_date=e.effective_date,
                expiration_date=e.expiration_date, policy_version=e.policy_version,
            ))
    return passages


# Require a complete source sentence differing only at a single quantity.
# Dates, policy versions, polarity, units, conditions and subject remain fixed.
_VALUE = re.compile(r"(?<![\w.])(?:\d+(?:\.\d+)?|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)(?!\w)", re.I)


def replacement(claim, passage):
    old, new = claim.claim_text, passage.quote
    # A reviewed contrast may explicitly negate the previous number after
    # the replacement sentence. Keep the whole passage as the citation.
    sentences = re.split(r"(?<=[.!?।])\s+", new)
    if len(sentences) == 2 and len(claim.numeric_mentions) == 1:
        mention = claim.numeric_mentions[0]
        quantity = f"{mention.value} {mention.unit or ''}".strip()
        if sentences[1] == f"It is not {quantity}.":
            new = sentences[0]
    a, b = list(_VALUE.finditer(old)), list(_VALUE.finditer(new))
    if (claim.source_raw_span != old or len(a) != 1 or len(b) != 1 or old == new
            or _VALUE.sub("#", old) != _VALUE.sub("#", new)
            or claim.date_mentions or claim.category == "date_historical"
            or re.search(r"\b(?:version|policy|year|v)\s*\d|\b(?:19|20)\d{2}\b", old + " " + new, re.I)
            or passage.content_type == "search_snippet" or passage.integrity_issues
            or (claim.location_scope and passage.jurisdiction and claim.location_scope != passage.jurisdiction)
            or (passage.policy_version and passage.policy_version not in old)):
        return None
    return new


def decide(claim, row, passages, span_valid):
    if not span_valid or not row or row.provider_error_category:
        return "human_review_required", "Missing verification, failed provider or invalid source span.", None
    if claim.assertion_type != "asserted" or claim.fact_checkability != "checkable":
        return "human_review_required", "Do not rewrite a rejection, attribution or non-assertion.", None
    kinds = {c.category.value for c in row.conflicts}
    if kinds & {"temporal", "jurisdictional", "applicability"} or row.provisional_verdict == "context_dependent":
        return "clarify", "Date, jurisdiction, version or eligibility scope needs clarification.", None
    if kinds & {"direct", "quantitative", "unresolved"} or row.provisional_verdict == "conflicting":
        return "qualify", "Evidence conflicts remain unresolved. Preserve the claim with a warning.", None
    if row.factual_verdict == "contradicted":
        strict, _ = strict_quality_gate(
            row.judgments, source_span_valid=span_valid, extraction_reviewed=claim.review_status == "reviewed",
            exploratory=row.exploratory, conflicts=row.conflicts,
        )
        options = {replacement(claim, p) for p in passages if p.relationship == "contradicts"}
        if (strict and row.provisional_verdict == "contradicted" and len(options) == 1
                and row.extraction_review_status == "reviewed" and row.source_span_grounding_status == "valid"
                and row.upstream_grounding_status == "grounded" and not row.rejected_model_judgments
                and None not in options and not any(c.requires_human_review for c in row.conflicts)
                and all(p.relationship == "contradicts" for p in passages)):
            return "correct", "Reviewed contradiction with one scope-preserving primary-source replacement.", options.pop()
        return "human_review_required", "No unique authorized replacement with identical scope.", None
    if row.provisional_verdict == "contradicted" or any(p.relationship == "contradicts" for p in passages):
        return "human_review_required", "A preliminary contradiction cannot authorize replacement.", None
    if any(p.relationship == "supports" and not p.integrity_issues for p in passages) and row.provisional_verdict == "supported":
        reason = ("Reviewed evidence supports the original." if row.factual_verdict == "supported"
                  else "Provisional support only. No documented error warrants changing the original.")
        return "no_change", reason, None
    if any(p.relationship == "partially_supports" for p in passages):
        return "qualify", "Only partial support is available. Preserve uncertainty.", None
    return "abstain", "Insufficient usable evidence to assert the claim or a replacement.", None


def plan(data: Inputs):
    claims = source_claims(data)
    verification = indexed(data.verification.results, "claim_id")
    retrieved = indexed(data.retrieval.results, "claim_id")
    assessments = indexed(data.assessment.assessments, "evidence_id")
    decisions = []
    for key, claim in claims.items():
        row = verification.get(key)
        passages = []
        if row:
            retrieval = retrieved.get(key)
            if (row.extracted_claim != claim or not retrieval or not retrieval.extracted_claim
                    or retrieval.extracted_claim.claim_text != claim.claim_text
                    or retrieval.extracted_claim.execution_id != data.target.execution_id
                    or not row.source_provenance or row.source_provenance.execution_id != data.target.execution_id
                    or row.source_assessment_run_id != data.assessment.assessment_run_id):
                raise ValueError("Claim snapshot mismatch")
            passages = grounded(claim, row, indexed(retrieval.evidence, "evidence_id"), assessments, data)
        valid = validate_claim_source_span(claim, data.target.raw_response) == "valid"
        action, reason, change = decide(claim, row, passages, valid)
        decisions.append(Decision(
            claim_id=key, action=action, reason=reason, claim_text=claim.claim_text,
            start=claim.source_start_offset, end=claim.source_end_offset, original_span=claim.source_raw_span,
            verdict=row.factual_verdict if row else "unassessed", provisional=row.provisional_verdict if row else None,
            evidence_ids=[j.evidence_id for j in row.judgments] if row else [], passages=passages,
            citation_statuses={j.evidence_id: j.citation.status.value for j in row.judgments} if row else {},
            original_extraction_review=claim.review_status.value,
            verifier_requested_model=row.verifier_requested_model_id if row else None,
            verifier_actual_model=row.verifier_actual_model_id if row else None,
            conflicts=[c.category.value for c in row.conflicts] if row else [],
            qualifications=[q for q in [claim.temporal_scope, claim.location_scope, *claim.date_mentions,
                                        *claim.applicability_qualifiers] if q],
            numbers=[f"{n.value} {n.unit or ''}".strip() for n in claim.numeric_mentions],
            replacement=change, review_required=not row or row.factual_verdict != "supported" or action != "no_change",
        ))
    return decisions
