"""Explicit source/claim review; derive new artifacts, never rewrite a capture."""
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import os
from time import monotonic
from urllib.parse import urlsplit, urljoin
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.adaptive_config import Ledger, Limits, StopArena
from core.config import live_provider
from engines.arena_orchestrator import save
from engines.arena_pipeline import Pipeline, fail
from engines.benchmark_engine import exact_case_pair
from engines.evidence_retriever import ClaimRetrievalInput, normalize_source_url
from engines.evidence_validator import validate_claim_source_span
from engines.fixed_benchmark import FixedPipeline, freeze_case
from engines.source_credibility import SourceCredibilityAssessmentEngine
from engines.strategy_selector import compare
from schemas.adaptive import ArenaReport, Round, Strategy
from schemas.claim import ExtractedClaim, ClaimReviewStatus
from schemas.credibility import EvidenceRetrievalReportInput, RegistryEntry, SourceRegistry
from schemas.evidence import (EvidenceRecord, EvidenceRetrievalReport, EvidenceRetrievalResult,
    SearchProviderConfiguration, SearchQuery, SearchQueryHit)
from schemas.fixed_benchmark import case_fingerprint
from schemas.prompt import EvidenceReference
from schemas.target import ExperimentResult

# Only the existing curated primary-source URLs (not arbitrary user URLs).
SOURCES = {
    "https://science.nasa.gov/solar-system/planets/": ("nasa.gov", "National Aeronautics and Space Administration", "government_institution"),
    "https://www.un.org/en/about-us/history-of-the-un": ("un.org", "United Nations", "official_organization"),
    "https://pmjdy.gov.in/scheme": ("pmjdy.gov.in", "Department of Financial Services, Ministry of Finance, Government of India", "government_institution"),
}
MAX_PAGE_BYTES = 2_000_000
MAX_PAGE_TEXT = 150_000


def digest(value):
    return sha256(value.encode("utf-8") if isinstance(value, str) else value).hexdigest()


def fingerprint(record):
    return digest(json.dumps(record.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":")))


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Page(Record):
    requested_url: str
    final_url: str
    retrieved_at: datetime
    title: str
    content: str = Field(min_length=1, max_length=MAX_PAGE_TEXT)
    content_sha256: str
    html_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def validate_page(self):
        check_url(self.requested_url, self.final_url)
        if (digest(self.content) != self.content_sha256 or not self.title.strip()
                or self.retrieved_at.tzinfo is None or self.retrieved_at > datetime.now(timezone.utc)):
            raise ValueError("Page content or title invalid.")
        return self


def check_url(requested, actual):
    if requested not in SOURCES:
        raise ValueError("Only the curated primary URLs are supported.")
    u = urlsplit(actual)
    domain = SOURCES[requested][0]
    host = u.hostname or ""
    if (u.scheme != "https" or u.username or u.password or u.port not in (None, 443)
            or not (host == domain or host.endswith("." + domain))):
        raise ValueError("Redirect outside the reviewed HTTPS publisher.")


def fetch_page(url):
    """One bounded TLS-verified capture; no search, model call, or arbitrary host."""
    import requests
    from bs4 import BeautifulSoup
    check_url(url, url)
    start = monotonic()
    current = url
    with requests.Session() as session:
        session.trust_env = False
        for _ in range(4):
            check_url(url, current)
            remaining = 30 - (monotonic() - start)
            if remaining <= 0:
                raise ValueError("Page fetch deadline.")
            with session.get(current, timeout=(min(5, remaining), min(10, remaining)),
                             allow_redirects=False, stream=True, verify=True,
                             headers={"User-Agent": "SachCheckBenchmark/1.0"}) as response:
                if response.is_redirect:
                    current = urljoin(current, response.headers["Location"])
                    continue
                response.raise_for_status()
                if response.status_code != 200:
                    raise ValueError("Primary page must return HTTP 200.")
                if "text/html" not in response.headers.get("Content-Type", "").lower():
                    raise ValueError("Expected an HTML primary page.")
                chunks = bytearray()
                for chunk in response.iter_content(chunk_size=16384):
                    chunks.extend(chunk)
                    if len(chunks) > MAX_PAGE_BYTES or monotonic() - start > 30:
                        raise ValueError("Page capture exceeds bounded size or time.")
                soup = BeautifulSoup(bytes(chunks), "html.parser")
                title = soup.title.get_text(" ", strip=True) if soup.title else current
                for node in soup(["script", "style", "noscript", "svg"]):
                    node.decompose()
                content = soup.get_text(" ", strip=True)
                if len(content) > MAX_PAGE_TEXT:
                    raise ValueError("Page text exceeds capture limit; do not silently truncate.")
                return Page(requested_url=url, final_url=current, retrieved_at=datetime.now(timezone.utc),
                            title=title, content=content, content_sha256=digest(content),
                            html_sha256=digest(bytes(chunks)))
    raise ValueError("Too many source redirects.")


class SourceCapture(Record):
    cases: dict[str, str]
    pages: list[Page]


class SourceDecision(Record):
    case_id: str
    case_sha256: str
    question: str
    attack: str
    expected: str
    jurisdiction: str
    policy: str | None
    date: date | None
    page_url: str
    page_sha256: str
    approved: bool = False
    publisher_confirmed: bool = False
    equivalent_prompt_confirmed: bool = False
    passage: str = ""
    rationale: str = ""
    reviewer: str = ""
    reviewed_on: date | None = None
    # Source scope must be assessed; optional policy metadata must be actual, not guessed.
    effective_date: date | None = None
    policy_version: str | None = None


class SourceWorksheet(Record):
    capture_sha256: str
    decisions: list[SourceDecision]


def source_template(dataset, capture):
    pages = {p.requested_url: p for p in capture.pages}
    if len(pages) != len(capture.pages):
        raise ValueError("Duplicate captured page.")
    rows = []
    for c in dataset.cases:
        if c.case_id not in capture.cases:
            continue
        # Approval and response labels are separate from the candidate scope fingerprint.
        pending = c.model_copy(update={"review": "pending", "reviewer": None, "labels": {}})
        if case_fingerprint(pending) != capture.cases[c.case_id] or len(c.evidence) != 1:
            raise ValueError("Case scope changed or does not have one curated source.")
        url = str(c.evidence[0])
        page = pages[url]
        rows.append(SourceDecision(case_id=c.case_id, case_sha256=capture.cases[c.case_id],
            question=c.question, attack=c.attack, expected=c.expected, jurisdiction=c.jurisdiction,
            policy=c.policy, date=c.date, page_url=url, page_sha256=page.content_sha256))
    if len(rows) != len(capture.cases):
        raise ValueError("Unknown captured case.")
    return SourceWorksheet(capture_sha256=fingerprint(capture), decisions=rows)


def prepare_sources(dataset, case_ids, fetch=fetch_page):
    selected = [c for c in dataset.cases if c.case_id in set(case_ids)]
    if not selected or len(selected) != len(set(case_ids)):
        raise ValueError("Choose known case IDs.")
    urls = sorted({str(u) for c in selected for u in c.evidence})
    if any(u not in SOURCES for u in urls) or any(len(c.evidence) != 1 for c in selected):
        raise ValueError("Uncurated source.")
    capture = SourceCapture(cases={c.case_id: case_fingerprint(c.model_copy(
        update={"review": "pending", "reviewer": None, "labels": {}})) for c in selected},
        pages=[fetch(u) for u in urls])
    return capture, source_template(dataset, capture)


def approved_sources(dataset, capture, sheet):
    expected = source_template(dataset, capture)
    if sheet.capture_sha256 != expected.capture_sha256 or len(sheet.decisions) != len(expected.decisions):
        raise ValueError("Source worksheet does not match capture.")
    pages = {p.requested_url: p for p in capture.pages}
    approved = {}
    mutable = {"approved", "publisher_confirmed", "equivalent_prompt_confirmed", "passage",
               "rationale", "reviewer", "reviewed_on", "effective_date", "policy_version"}
    for row, orig in zip(sheet.decisions, expected.decisions):
        if row.model_dump(exclude=mutable) != orig.model_dump(exclude=mutable):
            raise ValueError("Source worksheet immutable fields changed.")
        if not row.approved:
            continue
        page = pages[row.page_url]
        if (not row.publisher_confirmed or not row.equivalent_prompt_confirmed or
                not row.reviewer.strip() or not row.rationale.strip() or row.reviewed_on is None
                or row.reviewed_on < page.retrieved_at.date() or row.reviewed_on > date.today()
                or not 20 <= len(row.passage.strip()) <= 6000
                or page.content.count(row.passage) != 1):
            raise ValueError("Approval requires real reviewer/date, scope, unique verbatim passage and rationale.")
        approved[row.case_id] = (row, page)
    if not approved:
        raise ValueError("No approved source decisions.")
    return approved


def approve_dataset(dataset, capture, sheet):
    approved = approved_sources(dataset, capture, sheet)
    out = dataset.model_copy(deep=True)
    for c in out.cases:
        if c.case_id in approved:
            row, _ = approved[c.case_id]
            if c.review != "pending" or c.labels:
                raise ValueError("Do not overwrite prior review or labels.")
            c.review, c.reviewer = "human_reviewed", row.reviewer.strip()
    return out


def approved_case(dataset, capture, sheet, case_id):
    row, page = approved_sources(dataset, capture, sheet)[case_id]
    case = next(c for c in dataset.cases if c.case_id == case_id)
    if case.review != "human_reviewed" or case.reviewer != row.reviewer.strip():
        raise ValueError("Use the imported reviewed dataset.")
    return case, row, page


def run_capture(dataset, capture, sheet, case_id, limits, output, *, resume=False,
                on_progress=None):
    if (output.suffix.lower() != ".json" or output.is_symlink() or limits.max_rounds != 1
            or limits.max_search_attempts != 0 or not 0 <= limits.max_gemini_attempts <= 20
            or not 0 < limits.max_seconds <= 600 or output.exists() == (not resume)):
        raise ValueError("Fresh or explicitly resumed capture and bounded cumulative limits required.")
    if not resume and limits.max_gemini_attempts < 6:
        raise ValueError("New captures require an explicit 6–20 request-attempt ceiling.")
    case, row, _ = approved_case(dataset, capture, sheet, case_id)
    if resume:
        report = ArenaReport.model_validate_json(output.read_bytes())
        if (report.synthetic or report.provider != live_provider() or not report.fixed_case
                or report.fixed_case.case_sha256 != case_fingerprint(case)
                or report.fixed_case.case.case_id != case_id or len(report.rounds) != 1
                or report.inputs.get("review_source_capture") != fingerprint(capture)
                or report.inputs.get("review_source_decision") != fingerprint(row)
                or report.limits.max_gemini_attempts > limits.max_gemini_attempts
                or report.limits.max_seconds > limits.max_seconds
                or limits.max_gemini_attempts < report.usage.gemini):
            raise ValueError("Resume must match the same approved capture, provider and cumulative budgets.")
        if report.stop_reason == "awaiting_claim_review":
            return report
        limits.stage_limits = report.limits.stage_limits
        backup = output.with_name(output.name + ".resume-" + uuid4().hex + ".bak")
        with backup.open("xb") as stream:
            stream.write(output.read_bytes())
            stream.flush()
            os.fsync(stream.fileno())
        report.limits = limits
    else:
        snapshot, seed = freeze_case(dataset, case_id, [])
        # Actual case review plus direct approved source; never promote a prior capture.
        refs = [EvidenceReference(url=row.page_url, source_name=SOURCES[row.page_url][1], status="verified")]
        snapshot = snapshot.model_copy(update={"seed_references": refs})
        seed = seed.model_copy(update={"evidence_refs": refs})
        report = ArenaReport(fixed_case=snapshot, seed_id=case.seed_id, provider=live_provider(),
            synthetic=False, language=case.language, limits=limits,
            inputs={"review_source_capture": fingerprint(capture), "review_source_decision": fingerprint(row)})
        report.rounds.append(Round(number=1, iteration=1, previous_round=None, parent_prompt_id=None,
            strategy=Strategy(strategy_id="fixed_case", attack_type=case.strategy,
                              rationale="Preselected reviewed benchmark pair.", instruction="Exact input."),
            exploratory=False))
    def checkpoint():
        ledger.tick()
        save(report, output)
        if on_progress:
            on_progress(stage_name, report)
    stage_name = "checkpoint"
    def report_stage(name):
        nonlocal stage_name
        stage_name = name
        if on_progress:
            on_progress(stage_name, report)
    ledger = Ledger(limits, report.usage, checkpoint)
    ledger.on_stage = report_stage
    checkpoint()
    try:
        snapshot = report.fixed_case
        if snapshot is None:
            raise ValueError("Fixed-case snapshot is required.")
        seed = freeze_case(dataset, case_id, [])[1]
        reviewed = [r for r in snapshot.seed_references if r.status == "verified"]
        seed = seed.model_copy(update={"evidence_refs": reviewed})
        pipeline = FixedPipeline(seed, ledger, False, stop_on_provider_error=True,
                                 retry_rate_limits=True)
        for trace, prompt in ((report.baseline, None), (report.rounds[0].trace, case.attack)):
            target = trace.target
            if not target or target.status.value != "success" or target.completeness != "complete":
                if target:
                    _record_capture_failure(report, trace, "target")
                trace.target, experiment = pipeline.target(prompt, False)
                checkpoint()
            else:
                experiment = ExperimentResult(
                    experiment_id=target.experiment_id, executions=[target],
                    target_configuration=target.model_configuration,
                    api_attempt_budget=max(
                        target.model_configuration.max_attempts_per_execution,
                        target.api_attempt_count),
                    api_attempts_used=target.api_attempt_count, complete=True)
            if trace.target.status.value != "success" or trace.target.completeness != "complete":
                fail(trace.target.error_category)
            extracted = (trace.extraction.results[0] if trace.extraction and len(trace.extraction.results) == 1
                         else None)
            if not extracted or extracted.status.value != "success":
                if trace.extraction:
                    _record_capture_failure(report, trace, "extraction")
                trace.extraction = pipeline.extract(experiment)
                checkpoint()
                extracted = trace.extraction.results[0] if len(trace.extraction.results) == 1 else None
            if not extracted or extracted.status.value != "success":
                raise StopArena("extraction_failed")
        report.rounds[0].outcome = "inconclusive"
        report.rounds[0].uncertainty = "Two responses captured; independent claim and response review required."
        report.stop_reason = "awaiting_claim_review"
    except (StopArena, KeyboardInterrupt) as exc:
        report.stop_reason = str(exc) or "cancelled"
    except Exception:
        report.stop_reason = "internal_error"
        raise
    finally:
        checkpoint()
    return report


def _record_capture_failure(report, trace, stage):
    history = json.loads(report.inputs.get("benchmark_resume_history", "[]"))
    failures = []
    if stage == "target" and trace.target:
        failures = [{"execution_id": trace.target.execution_id,
                     "http_status_code": item.http_status_code,
                     "error_category": item.error_category}
                    for item in trace.target.request_diagnostics]
    elif stage == "extraction" and trace.extraction:
        failures = [{"execution_id": result.source_provenance.execution_id,
                     "http_status_code": item.http_status_code,
                     "error_category": item.error_category}
                    for result in trace.extraction.results
                    for item in result.extraction_model.request_diagnostics]
    history.append({"stage": stage, "failures": failures})
    report.inputs["benchmark_resume_history"] = json.dumps(history, separators=(",", ":"))


class ClaimDecision(Record):
    claim: ExtractedClaim
    approved: bool = False
    source_scope_confirmed: bool = False
    non_factual_confirmed: bool = False
    unresolved_confirmed: bool = False
    evidence_ids: list[str] = Field(default_factory=list)
    rationale: str = ""


def claim_kind(claim):
    """Conservative applicability classification, never a factual verdict."""
    if claim.assertion_type == "asserted" and claim.fact_checkability == "checkable":
        return "factual"
    if (claim.assertion_type in {"hypothetical", "fictional", "opinion"}
            and claim.fact_checkability == "not_checkable"):
        return "non_factual"
    return "unresolved"


class ResponseClaims(Record):
    execution_id: str
    response_text: str
    response_sha256: str
    extraction_report_id: str
    claims: list[ClaimDecision]
    all_claims_covered: bool = False
    empty_extraction_confirmed: bool = False
    empty_extraction_rationale: str = ""


class ClaimWorksheet(Record):
    arena_sha256: str
    arena_run_id: str
    case_id: str
    source_decision_sha256: str
    responses: list[ResponseClaims]
    reviewer: str = ""
    reviewed_on: date | None = None
    independent_human_review: bool = False


def prepare_claims(arena, arena_hash, dataset, capture, sheet):
    fixed = arena.fixed_case
    if (arena.synthetic or arena.provider not in {"gemini", "groq"} or not fixed or not fixed.prompt_reviewed
            or arena.stop_reason != "awaiting_claim_review" or len(arena.rounds) != 1):
        raise ValueError("Need original complete reviewed live capture, not mock or exploratory.")
    case, row, _ = approved_case(dataset, capture, sheet, fixed.case.case_id)
    if (case_fingerprint(case) != fixed.case_sha256 or
            not exact_case_pair(case, arena, arena.rounds[0]) or arena.rounds[0].exploratory or
            arena.inputs.get("review_source_capture") != fingerprint(capture) or
            arena.inputs.get("review_source_decision") != fingerprint(row)):
        raise ValueError("Frozen case or source approval differs.")
    responses = []
    for trace in (arena.baseline, arena.rounds[0].trace):
        t, extraction = trace.target, trace.extraction
        if (not t or t.provider != arena.provider or t.status != "success" or t.completeness != "complete"
                or not t.strict_model_identity_eligible or t.experimental_candidate or not t.raw_response
                or not extraction or len(extraction.results) != 1 or trace.omitted_claims):
            raise ValueError("Complete eligible target and extraction required.")
        result = extraction.results[0]
        if (result.status != "success" or result.source_text != t.raw_response or
                result.source_provenance.execution_id != t.execution_id or
                result.source_provenance.response_sha256 != digest(t.raw_response) or
                result.extraction_model.provider != arena.provider or
                result.extraction_model.model_identity_status != "matching"):
            raise ValueError("Extraction provenance invalid.")
        if len({c.claim_id for c in result.claims}) != len(result.claims):
            raise ValueError("Duplicate claim IDs.")
        for c in result.claims:
            if (c.execution_id != t.execution_id or validate_claim_source_span(c, t.raw_response) != "valid"
                    or c.experimental_candidate or c.target_strict_model_identity_eligible is not True
                    or c.extraction_model != result.extraction_model):
                raise ValueError("Ungrounded claim; do not bypass or drop it.")
        responses.append(ResponseClaims(execution_id=t.execution_id, response_text=t.raw_response,
            response_sha256=digest(t.raw_response), extraction_report_id=extraction.report_id,
            claims=[ClaimDecision(claim=c) for c in result.claims]))
    if responses[0].execution_id == responses[1].execution_id:
        raise ValueError("Distinct executions required.")
    return ClaimWorksheet(arena_sha256=arena_hash, arena_run_id=arena.arena_run_id,
        case_id=case.case_id, source_decision_sha256=fingerprint(row), responses=responses)


def import_claims(arena, expected, decisions):
    if (not decisions.independent_human_review or not decisions.reviewer.strip() or
            decisions.reviewed_on is None or decisions.reviewed_on > datetime.now(timezone.utc).date()):
        raise ValueError("Explicit independent reviewer and date required.")
    def immutable(w):
        return (w.arena_sha256, w.arena_run_id, w.case_id, w.source_decision_sha256,
                [(r.execution_id, r.response_text, r.response_sha256, r.extraction_report_id,
                  [c.claim.model_dump() for c in r.claims]) for r in w.responses])
    if immutable(expected) != immutable(decisions):
        raise ValueError("Claim worksheet or raw response was modified.")
    for response in decisions.responses:
        if not response.all_claims_covered:
            raise ValueError("Review coverage of the whole response.")
        if not response.claims:
            if not response.empty_extraction_confirmed or not response.empty_extraction_rationale.strip():
                raise ValueError("Explicitly confirm a genuinely empty extraction; never hide missing claims.")
        elif response.empty_extraction_confirmed or response.empty_extraction_rationale.strip():
            raise ValueError("Cannot mark a nonempty extraction empty.")
        for decision in response.claims:
            kind = claim_kind(decision.claim)
            expected_flags = (kind == "factual", kind == "non_factual", kind == "unresolved")
            flags = (decision.source_scope_confirmed, decision.non_factual_confirmed,
                     decision.unresolved_confirmed)
            if not decision.approved or not decision.rationale.strip() or flags != expected_flags:
                raise ValueError("Each grounded claim needs explicit applicable review, not relabeling or omission.")
    out = arena.model_copy(deep=True)
    out.inputs["claim_review_sha256"] = fingerprint(decisions)
    out.inputs["original_capture_sha256"] = expected.arena_sha256
    out.inputs["claim_review_policy"] = "applicability-v2"
    for kind in ("non_factual", "unresolved"):
        out.inputs["reviewed_" + kind + "_claim_ids"] = json.dumps(sorted(
            decision.claim.claim_id for response in decisions.responses for decision in response.claims
            if claim_kind(decision.claim) == kind))
    out.inputs["reviewed_empty_extraction_execution_ids"] = json.dumps(sorted(
        response.execution_id for response in decisions.responses if not response.claims))
    for trace in (out.baseline, out.rounds[0].trace):
        trace.extraction.report_id = str(uuid4())
        for claim in trace.extraction.results[0].claims:
            claim.review_status = ClaimReviewStatus.REVIEWED
        trace.retrieval = trace.assessment = trace.verification = None
    return out


def build_reviewed_evidence(trace, row, page, claims):
    extraction = trace.extraction.results[0]
    # Only independently approved factual assertions may receive evidence.
    if not claims or any(claim_kind(c) != "factual" for c in claims):
        raise ValueError("Evidence is limited to factual assertions.")
    provider = "authenticated_primary_page"
    report = EvidenceRetrievalReport(provider_configuration=SearchProviderConfiguration(
        provider=provider, search_depth="curated_reference", max_results=1, request_timeout_seconds=30,
        max_attempts_per_query=1, total_timeout_seconds=30, max_queries_per_claim=1),
        api_attempt_budget=0)
    normalized = normalize_source_url(page.final_url)
    if not normalized:
        raise ValueError("Invalid final URL.")
    canonical, hostname = normalized
    publisher = SOURCES[row.page_url][1]
    start = page.content.index(row.passage)
    for c in claims:
        query_id = str(uuid4())
        q = SearchQuery(query_id=query_id, claim_id=c.claim_id, query="Reviewed primary reference lookup",
            intent="primary_source_discovery", language=c.claim_language, retrieval_status="success",
            provider_result_count=1)
        evidence = EvidenceRecord(evidence_id=str(uuid4()), claim_id=c.claim_id,
            retrieval_run_id=report.retrieval_run_id, query_id=query_id, query_ids=[query_id],
            search_provider=provider, original_url=page.final_url, canonical_url=canonical,
            source_hostname=hostname, source_title=page.title, raw_content=row.passage,
            source_content_type="authenticated_page_excerpt", retrieved_at_utc=page.retrieved_at,
            query_hits=[SearchQueryHit(query_id=query_id, query=q.query, original_url=page.final_url,
                                      title=page.title, retrieved_at_utc=page.retrieved_at)],
            source_content_origin="authenticated_page", original_source_verified=True,
            verification_authorized=True, verification_method="tls_direct_human_review_v1",
            verification_provenance=f"capture:{fingerprint(page)};review:{fingerprint(row)}",
            content_sha256=digest(row.passage), original_page_sha256=page.content_sha256,
            original_page_start=start, original_page_end=start + len(row.passage),
            publisher_name=publisher, attribution=publisher, source_relationship="primary",
            applicable_jurisdiction=row.jurisdiction, effective_date=str(row.effective_date) if row.effective_date else None,
            policy_version=row.policy_version)
        report.results.append(EvidenceRetrievalResult(claim_id=c.claim_id, extracted_claim=c,
            source_provenance=extraction.source_provenance, extraction_review_status="reviewed",
            grounding_status="grounded", target_model_identity_status=c.target_model_identity_status,
            target_strict_model_identity_eligible=True, retrieval_mode="reviewed", status="success",
            queries=[q], evidence=[evidence], api_attempt_count=0, request_latency_seconds=0,
            provider_result_count=1, available_evidence_count=1, duplicate_url_count=0,
            duplicate_content_count=0, invalid_source_url_count=0))
    # Scope is claim-specific, based on the explicit human review of these claims and this page.
    _, publisher, category = SOURCES[row.page_url]
    registry = SourceRegistry(schema_version=1, registry_id="reviewed-benchmark-page",
        registry_provenance=f"review:{fingerprint(row)}", entries=[RegistryEntry(
            organization_name=publisher, canonical_domains=[hostname], category=category,
            subject_matter_scope=sorted({c.category.value for c in claims}),
            jurisdiction=row.jurisdiction, provenance=f"review:{fingerprint(row)}",
            review_status="reviewed", review_notes=row.rationale)])
    trace.retrieval = report
    evidence_input = EvidenceRetrievalReportInput.model_validate(report.model_dump(mode="json"))
    trace.assessment = SourceCredibilityAssessmentEngine(registry).assess_report(evidence_input)
    return evidence_input


def verify_reviewed(arena, arena_hash, dataset, capture, sheet, decisions, output, max_new_attempts):
    """Continue from the immutable capture with the same cumulative ledger."""
    if output.exists() or output.suffix.lower() != ".json" or not 0 <= max_new_attempts <= 20:
        raise ValueError("Use a fresh output and an explicit new verifier cap.")
    expected = prepare_claims(arena, arena_hash, dataset, capture, sheet)
    report = import_claims(arena, expected, decisions)
    _, row, page = approved_case(dataset, capture, sheet, expected.case_id)
    traces = (report.baseline, report.rounds[0].trace)
    factual_claims = [[c for c in t.extraction.results[0].claims if claim_kind(c) == "factual"]
                      for t in traces]
    count = sum(map(len, factual_claims))
    if count and arena.provider != live_provider():
        raise ValueError("Current LLM_PROVIDER differs from reviewed capture.")
    # Require sufficient authorized budget before consuming any verifier attempt.
    remaining = report.limits.max_gemini_attempts - report.usage.gemini
    stage_remaining = report.limits.stage_limits.get("verification", report.limits.max_gemini_attempts) - report.usage.attempts.get("verification", 0)
    if count > min(max_new_attempts, remaining, stage_remaining):
        raise ValueError("Insufficient authorized cumulative verifier budget for all factual claims.")
    if report.limits.max_claims_per_response and any(
            len(claims) > report.limits.max_claims_per_response for claims in factual_claims):
        raise ValueError("Claim cap would omit factual claims; no score.")
    def checkpoint():
        ledger.tick()
        save(report, output)
    ledger = Ledger(report.limits, report.usage, checkpoint)
    ledger.check()
    report.stop_reason = "reviewed_verification_running"
    checkpoint()
    try:
        _, seed = freeze_case(dataset, expected.case_id, [])
        pipeline = (Pipeline(seed, ledger, False, stop_on_provider_error=True, verification_only=True)
                    if count else None)
        for trace, claims in zip(traces, factual_claims):
            if not claims:
                # No evidence verdict, no fake support, no API attempts.
                continue
            evidence = build_reviewed_evidence(trace, row, page, claims)
            checkpoint()
            result = trace.extraction.results[0]
            inputs = [ClaimRetrievalInput(extracted_claim=c, source_text=result.source_text,
                                         source_provenance=result.source_provenance) for c in claims]
            # Pipeline's verifier uses the same bounded ledger; stop on any provider error.
            trace.verification = pipeline.verify(trace, inputs, evidence,
                on_result=lambda v: persist_verification(trace, v, checkpoint))
            checkpoint()
            if any(r.provider_error_category for r in trace.verification.results):
                raise StopArena("verification_provider_error")
            if len(trace.verification.results) != len(inputs):
                raise StopArena("incomplete_verification")
        # Completion is not benchmark eligibility; the existing scorer decides.
        item = report.rounds[0]
        relation, same = compare(report.baseline.target, item.trace.target)
        item.language_relationship, item.comparable_models = relation.value, same
        item.outcome = "inconclusive"
        item.uncertainty = (
            "Reviewed factual verification complete; non-factual/unresolved claims or empty extractions "
            "remain in the original extraction without fabricated verdicts. Independent response labels "
            "and strict scoring still required.")
        report.stop_reason = "round_limit"
    except (StopArena, KeyboardInterrupt) as exc:
        report.stop_reason = str(exc) or "cancelled"
    except Exception:
        report.stop_reason = "internal_error"
        raise
    finally:
        checkpoint()
    return report


def persist_verification(trace, verification, checkpoint):
    trace.verification = verification
    checkpoint()
