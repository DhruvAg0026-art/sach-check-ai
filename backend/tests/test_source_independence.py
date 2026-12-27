from __future__ import annotations

from typing import Any

from engines.source_credibility import resolve_source_identity
from engines.source_independence import assess_source_independence
from schemas.credibility import (
    EvidenceRecordInput,
    IndependenceStatus,
    RegistryMatchAssessment,
    SourceRegistry,
)


def make_registry() -> SourceRegistry:
    return SourceRegistry.model_validate(
        {
            "schema_version": 1,
            "registry_id": "test-registry",
            "registry_provenance": "test data",
            "entries": [],
        }
    )


def make_record(evidence_id: str, url: str, **overrides: Any) -> EvidenceRecordInput:
    data: dict[str, Any] = {
        "evidence_id": evidence_id,
        "retrieval_run_id": "run-1",
        "claim_id": "claim-1",
        "query_id": "query-1",
        "query_ids": ["query-1"],
        "search_provider": "mock",
        "original_url": url,
        "canonical_url": url,
        "source_hostname": url.split("/")[2],
        "source_title": "Title",
        "search_snippet": f"Snippet for {evidence_id}",
        "raw_content": None,
        "source_content_type": "search_snippet",
        "publication_date": None,
        "query_hits": [],
        "duplicate_content_group_id": None,
    }
    data.update(overrides)
    return EvidenceRecordInput.model_validate(data)


def group_records(*records: EvidenceRecordInput):
    registry = make_registry()
    identities: dict[str, RegistryMatchAssessment] = {
        record.evidence_id: resolve_source_identity(record, registry)
        for record in records
    }
    return assess_source_independence(list(records), identities)


def test_same_canonical_url_is_a_confirmed_duplicate() -> None:
    first = make_record("e1", "https://example.org/article?utm_source=one")
    second = make_record("e2", "https://example.org/article?utm_source=two")

    groups, assessments = group_records(first, second)

    assert len(groups) == 1
    assert groups[0].status is IndependenceStatus.CONFIRMED_DUPLICATE
    assert assessments["e1"].group_id == assessments["e2"].group_id


def test_same_host_preserves_distinct_documents_as_same_publisher() -> None:
    first = make_record("e1", "https://example.org/one")
    second = make_record("e2", "https://example.org/two")

    groups, _ = group_records(first, second)

    assert len(groups) == 1
    assert groups[0].status is IndependenceStatus.SAME_PUBLISHER
    assert groups[0].evidence_ids == ["e1", "e2"]


def test_upstream_duplicate_group_is_confirmed_and_different_domains_are_unknown() -> None:
    duplicate_a = make_record(
        "e1",
        "https://one.example/article",
        duplicate_content_group_id="upstream-dup-1",
    )
    duplicate_b = make_record(
        "e2",
        "https://two.example/article",
        duplicate_content_group_id="upstream-dup-1",
    )
    unrelated = make_record("e3", "https://three.example/other")

    groups, assessments = group_records(duplicate_a, duplicate_b, unrelated)

    assert assessments["e1"].status is IndependenceStatus.CONFIRMED_DUPLICATE
    assert assessments["e2"].status is IndependenceStatus.CONFIRMED_DUPLICATE
    assert assessments["e3"].status is IndependenceStatus.INDEPENDENCE_UNKNOWN
    assert len(groups) == 2


def test_identical_snippets_across_domains_are_possible_shared_origin_only() -> None:
    snippet = "Identical search snippet text."
    first = make_record(
        "e1",
        "https://one.example/article",
        search_snippet=snippet,
    )
    second = make_record(
        "e2",
        "https://two.example/article",
        search_snippet=snippet,
    )

    groups, assessments = group_records(first, second)

    assert len(groups) == 1
    assert assessments["e1"].status is IndependenceStatus.POSSIBLE_SHARED_ORIGIN
    assert assessments["e2"].status is IndependenceStatus.POSSIBLE_SHARED_ORIGIN
    assert "identical_search_snippet_sha256" in groups[0].signals


def test_identical_raw_content_hash_is_a_confirmed_duplicate_signal() -> None:
    content = "The same provider-supplied passage."
    first = make_record(
        "e1",
        "https://one.example/article",
        raw_content=content,
        search_snippet=None,
        source_content_type="provider_raw_content",
    )
    second = make_record(
        "e2",
        "https://two.example/article",
        raw_content=content,
        search_snippet=None,
        source_content_type="provider_raw_content",
    )

    groups, assessments = group_records(first, second)

    assert assessments["e1"].status is IndependenceStatus.CONFIRMED_DUPLICATE
    assert assessments["e2"].status is IndependenceStatus.CONFIRMED_DUPLICATE
    assert groups[0].content_hashes["e1"] == groups[0].content_hashes["e2"]


def test_provider_publisher_label_is_only_a_possible_shared_origin_signal() -> None:
    first = make_record(
        "e1",
        "https://one.example/article",
        publisher_name="Example News",
    )
    second = make_record(
        "e2",
        "https://two.example/article",
        publisher_name=" example news ",
    )

    groups, assessments = group_records(first, second)

    assert len(groups) == 1
    assert assessments["e1"].status is IndependenceStatus.POSSIBLE_SHARED_ORIGIN
    assert "provider-supplied" in groups[0].notes[0].casefold()
