"""Bounded evidence retrieval without credibility scoring or truth verdicts."""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import time
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import NAMESPACE_URL, uuid5

from pydantic import ValidationError

from core.search_budget import SearchCallBudget
from core.search_config import SearchSettings
from engines.claim_validator import (
    detect_claim_language,
    revalidate_claim_extraction_report,
)
from engines.query_generator import ClaimInput, SearchQueryGenerator
from providers.search_base import (
    SearchHit,
    SearchProvider,
    SearchProviderError,
    SearchRequest,
    SearchResponse,
)
from schemas.claim import (
    ClaimAssertionType,
    ClaimExtractionReport,
    ClaimExtractionStatus,
    ClaimFactCheckability,
    ClaimReviewStatus,
    ClaimSourceKind,
    ClaimSourceProvenance,
    ClaimSourceSpanStatus,
    ExtractedClaim,
)
from schemas.evidence import (
    ClaimGroundingStatus,
    EvidenceContentType,
    EvidenceRecord,
    EvidenceRetrievalReport,
    EvidenceRetrievalResult,
    RetrievalMode,
    RetrievalStatus,
    SearchAttemptDiagnostic,
    SearchProviderConfiguration,
    SearchQuery,
    SearchQueryHit,
    StandaloneClaim,
)
from schemas.target import ModelIdentityStatus

DEFAULT_EVIDENCE_DIRECTORY = Path(__file__).resolve().parents[1] / "generated_evidence"
_TRACKING_QUERY_KEYS = frozenset(
    {
        "fbclid",
        "gclid",
        "igshid",
        "mc_cid",
        "mc_eid",
        "ref",
        "ref_src",
        "yclid",
    }
)
_UNSUPPORTED_ASSERTIONS = frozenset(
    {
        ClaimAssertionType.REJECTED,
        ClaimAssertionType.HYPOTHETICAL,
        ClaimAssertionType.FICTIONAL,
        ClaimAssertionType.OPINION,
    }
)


@dataclass(frozen=True)
class ClaimRetrievalInput:
    """Claim plus optional upstream response and Module 2 provenance."""

    extracted_claim: ExtractedClaim | None = None
    standalone_claim: StandaloneClaim | None = None
    source_provenance: ClaimSourceProvenance | None = None
    source_text: str | None = None

    def __post_init__(self) -> None:
        if (self.extracted_claim is None) == (self.standalone_claim is None):
            raise ValueError(
                "Exactly one extracted_claim or standalone_claim is required."
            )

    @property
    def claim(self) -> ClaimInput:
        claim = self.extracted_claim or self.standalone_claim
        if claim is None:
            raise RuntimeError("Claim input invariant was violated.")
        return claim


@dataclass
class _EvidenceAccumulator:
    evidence_id: str
    claim_id: str
    retrieval_run_id: str
    search_provider: str
    original_url: str
    canonical_url: str
    hostname: str
    source_title: str | None
    search_snippet: str | None
    raw_content: str | None
    provider_relevance_score: float | None
    publication_date: str | None
    source_content_type: EvidenceContentType
    retrieved_at_utc: datetime
    query_hits: list[SearchQueryHit]
    query_ids: list[str]
    content_digest: str | None


def normalize_source_url(url: str) -> tuple[str, str] | None:
    """Return a safe canonical HTTP(S) URL and hostname, or None."""
    if not isinstance(url, str) or not url.strip() or len(url) > 4096:
        return None
    try:
        parsed = urlsplit(url.strip())
        port = parsed.port
    except ValueError:
        return None
    scheme = parsed.scheme.lower()
    hostname = parsed.hostname
    if (
        scheme not in {"http", "https"}
        or not hostname
        or any(ord(char) < 33 for char in url)
        or parsed.username is not None
        or parsed.password is not None
        or port is not None and not 1 <= port <= 65535
    ):
        return None
    try:
        ascii_hostname = hostname.encode("idna").decode("ascii").lower().rstrip(".")
    except UnicodeError:
        return None
    if not ascii_hostname:
        return None
    if ":" in ascii_hostname and not ascii_hostname.startswith("["):
        host_for_netloc = f"[{ascii_hostname}]"
    else:
        host_for_netloc = ascii_hostname
    default_port = (scheme == "http" and port == 80) or (
        scheme == "https" and port == 443
    )
    netloc = host_for_netloc if port is None or default_port else f"{host_for_netloc}:{port}"
    path = parsed.path or "/"
    query_items = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
        and key.lower() not in _TRACKING_QUERY_KEYS
    ]
    canonical = urlunsplit(
        (scheme, netloc, path, urlencode(query_items, doseq=True), "")
    )
    return canonical, ascii_hostname


def write_evidence_report_atomic(
    report: EvidenceRetrievalReport,
    output_path: Path,
) -> None:
    """Atomically persist one UTF-8 report snapshot."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=output_path.parent,
            prefix=f".{output_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(
                report.model_dump(mode="json"),
                temporary_file,
                ensure_ascii=False,
                indent=2,
            )
            temporary_file.write("\n")
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, output_path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def load_claim_inputs(path: Path) -> list[ClaimRetrievalInput]:
    """Load Module 3 reports, individual structured claims, or standalone claims."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("Claims file must contain valid UTF-8 JSON.") from exc

    if isinstance(payload, dict) and "results" in payload:
        try:
            report = ClaimExtractionReport.model_validate(payload)
        except ValidationError as exc:
            raise ValueError("Claims file is not a compatible extraction report.") from exc
        report = revalidate_claim_extraction_report(report)
        return [
            ClaimRetrievalInput(
                extracted_claim=claim,
                source_provenance=result.source_provenance,
                source_text=result.source_text,
            )
            for result in report.results
            if result.status is ClaimExtractionStatus.SUCCESS
            for claim in result.claims
        ]

    records = payload if isinstance(payload, list) else [payload]
    inputs: list[ClaimRetrievalInput] = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Each claims-file entry must be a JSON object.")
        inputs.append(_load_claim_input(record))
    return inputs


def _load_claim_input(record: Mapping[str, object]) -> ClaimRetrievalInput:
    if "extracted_claim" in record:
        try:
            claim = ExtractedClaim.model_validate(record["extracted_claim"])
            provenance = (
                ClaimSourceProvenance.model_validate(record["source_provenance"])
                if record.get("source_provenance") is not None
                else None
            )
            source_text = (
                record.get("source_text")
                if isinstance(record.get("source_text"), str)
                else None
            )
            return ClaimRetrievalInput(
                extracted_claim=claim,
                source_provenance=provenance,
                source_text=source_text,
            )
        except ValidationError as exc:
            raise ValueError("Invalid structured claim or provenance.") from exc

    if "claim_text" not in record:
        raise ValueError("Claims file entry must contain claim_text.")
    if "extraction_model" in record:
        try:
            return ClaimRetrievalInput(
                extracted_claim=ExtractedClaim.model_validate(record)
            )
        except ValidationError as exc:
            raise ValueError("Invalid structured extraction claim.") from exc

    claim_text = record.get("claim_text")
    if not isinstance(claim_text, str) or not claim_text.strip():
        raise ValueError("Standalone claim_text must not be blank.")
    standalone_data = dict(record)
    standalone_data.setdefault(
        "claim_id",
        str(uuid5(NAMESPACE_URL, f"sach-check-standalone:{claim_text}")),
    )
    if "claim_language" not in standalone_data:
        standalone_data["claim_language"] = detect_claim_language(claim_text)
    try:
        claim = StandaloneClaim.model_validate(standalone_data)
    except ValidationError as exc:
        raise ValueError("Invalid standalone claim.") from exc
    return ClaimRetrievalInput(standalone_claim=claim)


class EvidenceRetrievalEngine:
    """Search accepted claims using a bounded provider-call and time budget."""

    def __init__(
        self,
        provider: SearchProvider,
        settings: SearchSettings,
        *,
        attempt_budget: SearchCallBudget,
        max_queries_per_claim: int | None = None,
        output_path: Path | None = None,
        query_generator: SearchQueryGenerator | None = None,
        on_result=None,
    ) -> None:
        selected_queries = (
            settings.max_queries_per_claim
            if max_queries_per_claim is None
            else max_queries_per_claim
        )
        if not 1 <= selected_queries <= 10:
            raise ValueError("max_queries_per_claim must be from 1 to 10.")
        self.provider = provider
        self.settings = settings
        self.attempt_budget = attempt_budget
        self.max_queries_per_claim = min(
            selected_queries,
            settings.max_queries_per_claim,
        )
        self.output_path = output_path
        self.on_result = on_result
        self.query_generator = query_generator or SearchQueryGenerator()
        self.report = EvidenceRetrievalReport(
            provider_configuration=SearchProviderConfiguration(
                provider=provider.name,
                search_depth=settings.search_depth,
                max_results=settings.max_results,
                request_timeout_seconds=settings.request_timeout_seconds,
                max_attempts_per_query=settings.max_attempts,
                total_timeout_seconds=settings.total_timeout_seconds,
                max_queries_per_claim=self.max_queries_per_claim,
            ),
            api_attempt_budget=attempt_budget.max_calls,
            api_attempts_remaining=attempt_budget.remaining,
        )

    def run(
        self,
        claims: Sequence[ClaimRetrievalInput],
        *,
        include_exploratory: bool = False,
        selected_claim_ids: Sequence[str] | None = None,
    ) -> EvidenceRetrievalReport:
        selected = self._select_claims(claims, selected_claim_ids)
        started = time.monotonic()
        deadline = started + self.settings.total_timeout_seconds
        self._persist()
        rate_limited_run = False
        for item in selected:
            if rate_limited_run:
                result = self._stopped_result(
                    item,
                    reason="provider_rate_limited_before_claim",
                )
            else:
                result = self._retrieve_claim(
                    item,
                    include_exploratory=include_exploratory,
                    deadline=deadline,
                )
                rate_limited_run = "rate_limited" in result.error_categories
            self.report.results.append(result)
            self.report.api_attempts_used = self.attempt_budget.calls_used
            self.report.api_attempts_remaining = self.attempt_budget.remaining
            self.report.total_request_latency_seconds += (
                result.request_latency_seconds
            )
            self._persist()
            if self.on_result:
                self.on_result(self.report)
        return self.report

    def _stopped_result(
        self,
        item: ClaimRetrievalInput,
        *,
        reason: str,
    ) -> EvidenceRetrievalResult:
        identity_status, strict_eligible = self._target_identity(item)
        return EvidenceRetrievalResult(
            claim_id=item.claim.claim_id,
            extracted_claim=item.extracted_claim,
            standalone_claim=item.standalone_claim,
            source_provenance=item.source_provenance,
            extraction_review_status=(
                item.extracted_claim.review_status
                if item.extracted_claim is not None
                else None
            ),
            grounding_status=self._grounding_status(item),
            target_model_identity_status=identity_status,
            target_strict_model_identity_eligible=strict_eligible,
            skip_reason=reason,
            status=RetrievalStatus.SKIPPED,
            api_attempt_count=0,
            request_latency_seconds=0,
            provider_result_count=0,
            available_evidence_count=0,
            duplicate_url_count=0,
            duplicate_content_count=0,
            invalid_source_url_count=0,
        )

    @staticmethod
    def _select_claims(
        claims: Sequence[ClaimRetrievalInput],
        selected_claim_ids: Sequence[str] | None,
    ) -> list[ClaimRetrievalInput]:
        if selected_claim_ids is None:
            return list(claims)
        by_id = {item.claim.claim_id: item for item in claims}
        unknown = [claim_id for claim_id in selected_claim_ids if claim_id not in by_id]
        if unknown:
            raise ValueError("Unknown claim ID(s): " + ", ".join(unknown))
        return [
            by_id[claim_id]
            for claim_id in dict.fromkeys(selected_claim_ids)
        ]

    def _retrieve_claim(
        self,
        item: ClaimRetrievalInput,
        *,
        include_exploratory: bool,
        deadline: float,
    ) -> EvidenceRetrievalResult:
        claim = item.claim
        grounding_status = self._grounding_status(item)
        review_status = (
            item.extracted_claim.review_status
            if item.extracted_claim is not None
            else None
        )
        identity_status, strict_eligible = self._target_identity(item)
        mode, skip_reason = self._eligibility(
            item,
            grounding_status=grounding_status,
            include_exploratory=include_exploratory,
            identity_eligible=strict_eligible,
        )
        base_result = {
            "claim_id": claim.claim_id,
            "extracted_claim": item.extracted_claim,
            "standalone_claim": item.standalone_claim,
            "source_provenance": item.source_provenance,
            "extraction_review_status": review_status,
            "grounding_status": grounding_status,
            "target_model_identity_status": identity_status,
            "target_strict_model_identity_eligible": strict_eligible,
            "retrieval_mode": mode,
        }
        if skip_reason is not None:
            return EvidenceRetrievalResult(
                **base_result,
                skip_reason=skip_reason,
                status=RetrievalStatus.SKIPPED,
                api_attempt_count=0,
                request_latency_seconds=0,
                provider_result_count=0,
                available_evidence_count=0,
                duplicate_url_count=0,
                duplicate_content_count=0,
                invalid_source_url_count=0,
            )

        queries = self.query_generator.generate(
            claim,
            max_queries=self.max_queries_per_claim,
        )
        if not queries:
            return EvidenceRetrievalResult(
                **base_result,
                skip_reason="no_safe_search_query",
                status=RetrievalStatus.SKIPPED,
                api_attempt_count=0,
                request_latency_seconds=0,
                provider_result_count=0,
                available_evidence_count=0,
                duplicate_url_count=0,
                duplicate_content_count=0,
                invalid_source_url_count=0,
            )

        calls_before = self.attempt_budget.calls_used
        total_latency = 0.0
        provider_result_count = 0
        duplicate_url_count = 0
        invalid_source_url_count = 0
        successful_queries = 0
        failed_queries = 0
        budget_exhausted = False
        timed_out = False
        rate_limited = False
        error_categories: list[str] = []
        attempt_diagnostics: list[SearchAttemptDiagnostic] = []
        evidence_by_url: dict[str, _EvidenceAccumulator] = {}

        completed_queries: list[SearchQuery] = []
        for query in queries:
            query_calls_before = self.attempt_budget.calls_used
            query_latency = 0.0
            query_results = 0
            query_errors: list[str] = []
            query_status: RetrievalStatus | None = None
            query_succeeded = False
            attempt_number = 0

            while attempt_number < self.settings.max_attempts:
                remaining_time = deadline - time.monotonic()
                if remaining_time <= 0:
                    timed_out = True
                    query_status = RetrievalStatus.TIMEOUT
                    query_errors.append("timeout")
                    break
                if self.provider.uses_api and not self.attempt_budget.reserve():
                    budget_exhausted = True
                    query_status = RetrievalStatus.BUDGET_EXHAUSTED
                    query_errors.append("budget_exhausted")
                    error_categories.append("budget_exhausted")
                    break

                attempt_number += 1
                request = SearchRequest(
                    query=query.query,
                    search_depth=self.settings.search_depth,
                    max_results=self.settings.max_results,
                    timeout_seconds=min(
                        self.settings.request_timeout_seconds,
                        remaining_time,
                    ),
                )
                request_started = time.monotonic()
                try:
                    response = self.provider.search(request)
                except SearchProviderError as exc:
                    latency = max(0.0, time.monotonic() - request_started)
                    total_latency += latency
                    query_latency += latency
                    error_categories.append(exc.category)
                    query_errors.append(exc.category)
                    if exc.category == "rate_limited":
                        rate_limited = True
                    attempt_status = self._status_for_error(exc.category)
                    attempt_diagnostics.append(
                        SearchAttemptDiagnostic(
                            query_id=query.query_id,
                            attempt_number=attempt_number,
                            status=attempt_status,
                            request_latency_seconds=latency,
                            error_category=exc.category,
                        )
                    )
                    if (
                        exc.retryable
                        and attempt_number < self.settings.max_attempts
                    ):
                        if self.provider.uses_api and self.attempt_budget.remaining == 0:
                            budget_exhausted = True
                            query_errors.append("budget_exhausted")
                            query_status = RetrievalStatus.BUDGET_EXHAUSTED
                            break
                        remaining_time = deadline - time.monotonic()
                        if remaining_time > 0:
                            time.sleep(min(0.1, remaining_time))
                            continue
                        timed_out = True
                        query_status = RetrievalStatus.TIMEOUT
                        query_errors.append("timeout")
                    else:
                        query_status = attempt_status
                    break

                latency = max(0.0, time.monotonic() - request_started)
                total_latency += latency
                query_latency += latency
                query_succeeded = True
                successful_queries += 1
                query_results = len(response.hits)
                provider_result_count += query_results
                added_duplicates, invalid_urls = self._collect_hits(
                    query,
                    response,
                    evidence_by_url,
                )
                duplicate_url_count += added_duplicates
                invalid_source_url_count += invalid_urls
                if invalid_urls:
                    query_errors.append("invalid_source_url")
                    error_categories.append("invalid_source_url")
                attempt_diagnostics.append(
                    SearchAttemptDiagnostic(
                        query_id=query.query_id,
                        attempt_number=attempt_number,
                        status=RetrievalStatus.SUCCESS,
                        request_latency_seconds=latency,
                    )
                )
                query_status = RetrievalStatus.SUCCESS
                break

            if not query_succeeded and query_status is None:
                if budget_exhausted:
                    query_status = RetrievalStatus.BUDGET_EXHAUSTED
                elif timed_out:
                    query_status = RetrievalStatus.TIMEOUT
                else:
                    query_status = RetrievalStatus.FAILED
            if query_status is not RetrievalStatus.SUCCESS:
                failed_queries += 1
            completed_queries.append(
                query.model_copy(
                    update={
                        "retrieval_status": query_status,
                        "provider_result_count": query_results,
                        "api_attempt_count": (
                            self.attempt_budget.calls_used - query_calls_before
                        ),
                        "request_latency_seconds": query_latency,
                        "error_categories": list(dict.fromkeys(query_errors)),
                    }
                )
            )
            if budget_exhausted or timed_out:
                break
            if rate_limited:
                break

        evidence, duplicate_content_count = self._build_evidence_records(
            evidence_by_url
        )
        if evidence:
            status = (
                RetrievalStatus.PARTIAL_SUCCESS
                if failed_queries or invalid_source_url_count
                else RetrievalStatus.SUCCESS
            )
        elif budget_exhausted:
            status = RetrievalStatus.BUDGET_EXHAUSTED
        elif timed_out or "timeout" in error_categories:
            status = RetrievalStatus.TIMEOUT
        elif "rate_limited" in error_categories:
            status = RetrievalStatus.RATE_LIMITED
        elif error_categories or invalid_source_url_count:
            status = RetrievalStatus.FAILED
        else:
            status = RetrievalStatus.NO_RESULTS

        return EvidenceRetrievalResult(
            **base_result,
            status=status,
            queries=completed_queries,
            evidence=evidence,
            attempts=attempt_diagnostics,
            api_attempt_count=self.attempt_budget.calls_used - calls_before,
            request_latency_seconds=total_latency,
            provider_result_count=provider_result_count,
            available_evidence_count=len(evidence),
            duplicate_url_count=duplicate_url_count,
            duplicate_content_count=duplicate_content_count,
            invalid_source_url_count=invalid_source_url_count,
            error_categories=list(dict.fromkeys(error_categories)),
        )

    @staticmethod
    def _grounding_status(
        item: ClaimRetrievalInput,
    ) -> ClaimGroundingStatus:
        if item.standalone_claim is not None:
            return ClaimGroundingStatus.UNGROUNDED
        claim = item.extracted_claim
        if claim is None or not (
            claim.source_span_valid
            and claim.source_span_status
            in {
                ClaimSourceSpanStatus.EXACT,
                ClaimSourceSpanStatus.FORMATTING_ALIGNED,
            }
            and claim.source_raw_span
        ):
            return ClaimGroundingStatus.UNGROUNDED
        if item.source_text is not None:
            start = claim.source_start_offset
            end = claim.source_end_offset
            if (
                start is None
                or end is None
                or end < start
                or item.source_text[start:end] != claim.source_raw_span
            ):
                return ClaimGroundingStatus.UNGROUNDED
        return ClaimGroundingStatus.GROUNDED

    @staticmethod
    def _target_identity(
        item: ClaimRetrievalInput,
    ) -> tuple[ModelIdentityStatus | None, bool | None]:
        claim = item.extracted_claim
        provenance = item.source_provenance
        status = (
            claim.target_model_identity_status
            if claim is not None and claim.target_model_identity_status is not None
            else provenance.target_model_identity_status
            if provenance is not None
            else None
        )
        eligible = (
            claim.target_strict_model_identity_eligible
            if claim is not None
            and claim.target_strict_model_identity_eligible is not None
            else provenance.target_strict_model_identity_eligible
            if provenance is not None
            else None
        )
        return status, eligible

    @classmethod
    def _eligibility(
        cls,
        item: ClaimRetrievalInput,
        *,
        grounding_status: ClaimGroundingStatus,
        include_exploratory: bool,
        identity_eligible: bool | None,
    ) -> tuple[RetrievalMode | None, str | None]:
        claim = item.claim
        if claim.assertion_type in _UNSUPPORTED_ASSERTIONS:
            return None, f"assertion_type_{claim.assertion_type.value}"
        if claim.fact_checkability is not ClaimFactCheckability.CHECKABLE:
            return None, "claim_not_checkable"
        if item.standalone_claim is not None:
            if not include_exploratory:
                return None, "standalone_claim_requires_exploratory_opt_in"
            return RetrievalMode.EXPLORATORY, None
        if grounding_status is not ClaimGroundingStatus.GROUNDED:
            return None, "claim_source_span_not_grounded"

        claim_reviewed = (
            item.extracted_claim is not None
            and item.extracted_claim.review_status is ClaimReviewStatus.REVIEWED
        )
        target_execution = (
            item.source_provenance is not None
            and item.source_provenance.source_kind
            is ClaimSourceKind.TARGET_EXECUTION
        )
        identity_is_eligible = not target_execution or identity_eligible is True
        experimental = (
            item.extracted_claim.experimental_candidate is True
            if item.extracted_claim is not None
            else False
        )
        if claim_reviewed and identity_is_eligible and not experimental:
            return RetrievalMode.REVIEWED, None
        if not include_exploratory:
            if not claim_reviewed:
                return None, "claim_requires_human_review"
            if not identity_is_eligible:
                return None, "target_model_identity_ineligible"
            return None, "experimental_claim_requires_exploratory_opt_in"
        return RetrievalMode.EXPLORATORY, None

    def _collect_hits(
        self,
        query: SearchQuery,
        response: SearchResponse,
        evidence_by_url: dict[str, _EvidenceAccumulator],
    ) -> tuple[int, int]:
        duplicate_urls = 0
        invalid_urls = 0
        retrieved_at = datetime.now(timezone.utc)
        for hit in response.hits:
            if hit.url is None:
                invalid_urls += 1
                continue
            normalized_url = normalize_source_url(hit.url)
            if normalized_url is None:
                invalid_urls += 1
                continue
            canonical_url, hostname = normalized_url
            if canonical_url in evidence_by_url:
                duplicate_urls += 1
                evidence = evidence_by_url[canonical_url]
                evidence.query_hits.append(
                    self._query_hit(query, hit, retrieved_at)
                )
                if query.query_id not in evidence.query_ids:
                    evidence.query_ids.append(query.query_id)
                continue

            snippet = hit.snippet if isinstance(hit.snippet, str) else None
            raw_content = (
                hit.raw_content if isinstance(hit.raw_content, str) else None
            )
            content_type = (
                EvidenceContentType.PROVIDER_RAW_CONTENT
                if raw_content
                else EvidenceContentType.SEARCH_SNIPPET
                if snippet
                else EvidenceContentType.UNAVAILABLE
            )
            score = (
                hit.relevance_score
                if hit.relevance_score is not None
                and math.isfinite(hit.relevance_score)
                else None
            )
            evidence_id = str(
                uuid5(
                    NAMESPACE_URL,
                    f"sach-check-evidence:{query.claim_id}:{canonical_url}",
                )
            )
            content = raw_content or snippet
            content_digest = self._content_digest(content)
            evidence_by_url[canonical_url] = _EvidenceAccumulator(
                evidence_id=evidence_id,
                claim_id=query.claim_id,
                retrieval_run_id=self.report.retrieval_run_id,
                search_provider=self.provider.name,
                original_url=hit.url,
                canonical_url=canonical_url,
                hostname=hostname,
                source_title=hit.title,
                search_snippet=snippet,
                raw_content=raw_content,
                provider_relevance_score=score,
                publication_date=hit.published_date or None,
                source_content_type=content_type,
                retrieved_at_utc=retrieved_at,
                query_hits=[self._query_hit(query, hit, retrieved_at)],
                query_ids=[query.query_id],
                content_digest=content_digest,
            )
        return duplicate_urls, invalid_urls

    @staticmethod
    def _query_hit(
        query: SearchQuery,
        hit: SearchHit,
        retrieved_at: datetime,
    ) -> SearchQueryHit:
        return SearchQueryHit(
            query_id=query.query_id,
            query=query.query,
            original_url=hit.url or "",
            title=hit.title,
            snippet=hit.snippet,
            relevance_score=(
                hit.relevance_score
                if hit.relevance_score is not None
                and math.isfinite(hit.relevance_score)
                else None
            ),
            publication_date=hit.published_date or None,
            retrieved_at_utc=retrieved_at,
        )

    def _build_evidence_records(
        self,
        evidence_by_url: dict[str, _EvidenceAccumulator],
    ) -> tuple[list[EvidenceRecord], int]:
        digest_urls: dict[str, set[str]] = {}
        for canonical_url, evidence in evidence_by_url.items():
            if evidence.content_digest:
                digest_urls.setdefault(evidence.content_digest, set()).add(
                    canonical_url
                )
        content_groups = {
            digest: str(
                uuid5(NAMESPACE_URL, f"sach-check-content:{digest}")
            )
            for digest, urls in digest_urls.items()
            if len(urls) > 1
        }
        duplicate_content_count = sum(
            len(urls) - 1
            for urls in digest_urls.values()
            if len(urls) > 1
        )
        records = [
            EvidenceRecord(
                evidence_id=evidence.evidence_id,
                retrieval_run_id=evidence.retrieval_run_id,
                claim_id=evidence.claim_id,
                query_id=evidence.query_ids[0],
                query_ids=evidence.query_ids,
                search_provider=evidence.search_provider,
                original_url=evidence.original_url,
                canonical_url=evidence.canonical_url,
                source_hostname=evidence.hostname,
                source_title=evidence.source_title,
                search_snippet=evidence.search_snippet,
                raw_content=evidence.raw_content,
                source_content_type=evidence.source_content_type,
                provider_relevance_score=evidence.provider_relevance_score,
                publication_date=evidence.publication_date,
                retrieved_at_utc=evidence.retrieved_at_utc,
                query_hits=evidence.query_hits,
                duplicate_content_group_id=(
                    content_groups.get(evidence.content_digest)
                    if evidence.content_digest
                    else None
                ),
            )
            for evidence in evidence_by_url.values()
        ]
        return records, duplicate_content_count

    @staticmethod
    def _content_digest(content: str | None) -> str | None:
        if content is None or not content.strip():
            return None
        normalized = " ".join(
            unicodedata.normalize("NFC", content).casefold().split()
        )
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    @staticmethod
    def _status_for_error(category: str) -> RetrievalStatus:
        if category == "timeout":
            return RetrievalStatus.TIMEOUT
        if category == "rate_limited":
            return RetrievalStatus.RATE_LIMITED
        return RetrievalStatus.FAILED

    def _persist(self) -> None:
        if self.output_path is not None:
            write_evidence_report_atomic(self.report, self.output_path)
