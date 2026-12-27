"""Read upstream reports as untrusted data. Retain identifiers and typed signals only."""
import hashlib
import json

from engines.adaptive_attacker import prompt_key
from engines.evidence_seed_generator import propose
from engines.strategy_selector import claim_signals, feedback
from engines.target import load_prompt_candidates
from schemas.claim import ClaimExtractionReport
from schemas.credibility import EvidenceRetrievalReportInput, SourceAssessmentReport
from schemas.prompt import AdversarialPrompt
from schemas.target import ExperimentResult
from schemas.verification import VerificationReport


def add_evidence(report, record, claim, quote=None):
    proposal = propose(record, claim, quote)
    if proposal and not any(s.evidence_id == proposal.evidence_id for s in report.evidence_seeds):
        report.evidence_seeds.append(proposal)


def consume_verification(report, verification):
    selected = [r for r in verification.results
                if getattr(r.source_provenance, "seed_id", None) == report.seed_id
                or getattr(r.extracted_claim, "seed_id", None) == report.seed_id]
    if not selected:
        raise ValueError("No matching verification rows")
    for row in selected:
        report.feedback_claims[row.claim_id] = sorted(feedback([row]))
        if row.extracted_claim and row.extracted_claim.prompt_id:
            report.prior_prompt_id = row.extracted_claim.prompt_id
        for j in row.judgments:
            add_evidence(report, j.source_assessment.upstream_evidence,
                         row.extracted_claim or row.standalone_claim,
                         j.citation.cited_passage if j.citation.status == "grounded" else None)
    report.inputs["verification:" + verification.verification_run_id] = verification.upstream_retrieval_run_id
    signals = feedback(selected)
    if "rejected_premise" in signals:
        signals.add("resistant")
    return signals


def ingest(report, paths):
    signals = set()
    claims = {}
    verified = set()
    for path in paths:
        raw = path.read_bytes()
        data = json.loads(raw)
        report.inputs[str(path)] = hashlib.sha256(raw).hexdigest()
        if isinstance(data, list) or "tasks" in data or "accepted_prompts" in data:
            prompts = ([AdversarialPrompt.model_validate(p) for p in data] if isinstance(data, list)
                       else [c.prompt for c in load_prompt_candidates(path)])
            for p in prompts:
                if p.question_id == report.seed_id:
                    report.prior_prompt_keys.append(prompt_key(p.generated_prompt))
                    report.prior_prompt_id = p.prompt_id
        elif "verification_run_id" in data:
            verification = VerificationReport.model_validate(data)
            signals.update(consume_verification(report, verification))
            verified.update(row.claim_id for row in verification.results)
        elif "assessment_run_id" in data:
            for a in SourceAssessmentReport.model_validate(data).assessments:
                if a.upstream_claim and a.upstream_claim.seed_id == report.seed_id:
                    claims[a.claim_id] = a.upstream_claim
                    add_evidence(report, a.upstream_evidence, a.upstream_claim)
                    if a.temporal_applicability.status == "possible_stale":
                        signals.add("temporal")
        elif "retrieval_run_id" in data:
            for r in EvidenceRetrievalReportInput.model_validate(data).results:
                claim = r.extracted_claim or r.standalone_claim
                if claim and claim.seed_id == report.seed_id:
                    claims[r.claim_id] = claim
                    for e in r.evidence:
                        add_evidence(report, e, claim)
                    if not r.evidence:
                        signals.add("gap")
        elif "experiment_id" in data:
            for t in ExperimentResult.model_validate(data).executions:
                if t.seed_id == report.seed_id:
                    if t.status != "success":
                        signals.add("execution_failed")
                    elif t.raw_response and any(c.isdecimal() for c in t.raw_response):
                        # A lexical cue selects a probe only. It cannot establish truth.
                        signals.add("numerical")
                    if t.adversarial_prompt_id:
                        report.prior_prompt_keys.append(prompt_key(t.input_prompt))
                        report.prior_prompt_id = t.adversarial_prompt_id
                        if t.language != report.language:
                            signals.add("language")
        else:
            for result in ClaimExtractionReport.model_validate(data).results:
                if result.source_provenance.seed_id == report.seed_id:
                    for claim in result.claims:
                        claims[claim.claim_id] = claim
                    if not result.claims:
                        signals.add("gap")
    for claim_id, claim in claims.items():
        if claim_id not in verified:
            observations = claim_signals(claim) | {"gap"}
            report.feedback_claims[claim_id] = sorted(observations)
            signals.update(observations)
    report.observations = sorted(signals | set(report.observations))
