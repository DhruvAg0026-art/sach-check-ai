"""Conservative source-origin grouping from explicit metadata signals."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass, field
from uuid import NAMESPACE_URL, uuid5

from schemas.credibility import (
    EvidenceRecordInput,
    IndependenceStatus,
    RegistryMatchAssessment,
    SourceIndependenceGroup,
)


@dataclass(frozen=True)
class EvidenceIndependence:
    group_id: str
    status: IndependenceStatus


@dataclass
class _Relation:
    evidence_ids: set[str]
    status: IndependenceStatus
    signal: str
    note: str
    content_hashes: dict[str, str] = field(default_factory=dict)


_RELATION_PRIORITY = {
    IndependenceStatus.INDEPENDENCE_UNKNOWN: 0,
    IndependenceStatus.INDEPENDENT_ORIGIN_SUPPORTED: 1,
    IndependenceStatus.POSSIBLE_SHARED_ORIGIN: 2,
    IndependenceStatus.SAME_PUBLISHER: 3,
    IndependenceStatus.CONFIRMED_DUPLICATE: 4,
}


def assess_source_independence(
    records: list[EvidenceRecordInput],
    identities: dict[str, RegistryMatchAssessment],
) -> tuple[list[SourceIndependenceGroup], dict[str, EvidenceIndependence]]:
    """Group records only when a concrete URL, host, or content signal exists."""
    identifiers = [record.evidence_id for record in records]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Evidence IDs must be unique within an assessment report.")

    parent = {identifier: identifier for identifier in identifiers}
    relations: list[_Relation] = []
    content_hash_by_id: dict[str, str] = {}

    def find(identifier: str) -> str:
        while parent[identifier] != identifier:
            parent[identifier] = parent[parent[identifier]]
            identifier = parent[identifier]
        return identifier

    def add_relation(
        evidence_ids: set[str],
        status: IndependenceStatus,
        signal: str,
        note: str,
        content_hashes: dict[str, str] | None = None,
    ) -> None:
        if len(evidence_ids) < 2:
            return
        ordered_ids = sorted(evidence_ids)
        first = ordered_ids[0]
        for identifier in ordered_ids[1:]:
            root = find(identifier)
            parent[root] = find(first)
        relations.append(
            _Relation(
                evidence_ids=evidence_ids,
                status=status,
                signal=signal,
                note=note,
                content_hashes=content_hashes or {},
            )
        )

    by_upstream_duplicate: dict[str, set[str]] = defaultdict(set)
    by_url: dict[str, set[str]] = defaultdict(set)
    by_host: dict[str, set[str]] = defaultdict(set)
    by_publisher: dict[str, set[str]] = defaultdict(set)
    by_content: dict[tuple[str, str], set[str]] = defaultdict(set)

    for record in records:
        evidence_id = record.evidence_id
        if record.duplicate_content_group_id:
            by_upstream_duplicate[record.duplicate_content_group_id].add(evidence_id)
        identity = identities[evidence_id]
        if identity.canonical_source_url:
            by_url[identity.canonical_source_url].add(evidence_id)
        if identity.parsed_hostname:
            by_host[identity.parsed_hostname].add(evidence_id)

        publisher = _normalized_label(record.publisher_name)
        if publisher:
            by_publisher[publisher].add(evidence_id)

        if record.raw_content:
            digest = _content_digest(record.raw_content)
            content_hash_by_id[evidence_id] = digest
            content_type = (
                "local_document"
                if record.source_content_origin == "local_document"
                else "raw_content"
            )
            by_content[(content_type, digest)].add(evidence_id)
        elif record.search_snippet:
            digest = _content_digest(record.search_snippet)
            content_hash_by_id[evidence_id] = digest
            by_content[("search_snippet", digest)].add(evidence_id)

    for duplicate_id, evidence_ids in by_upstream_duplicate.items():
        add_relation(
            evidence_ids,
            IndependenceStatus.CONFIRMED_DUPLICATE,
            "upstream_duplicate_content_group",
            f"Module 4 assigned duplicate-content group {duplicate_id}.",
        )

    for evidence_ids in by_url.values():
        add_relation(
            evidence_ids,
            IndependenceStatus.CONFIRMED_DUPLICATE,
            "same_canonical_url",
            "Records resolve to the same validated HTTP(S) URL.",
        )

    for (content_type, digest), evidence_ids in by_content.items():
        hashes = {identifier: digest for identifier in evidence_ids}
        if content_type in {"raw_content", "local_document"}:
            local = content_type == "local_document"
            add_relation(
                evidence_ids,
                IndependenceStatus.CONFIRMED_DUPLICATE,
                (
                    "identical_local_document_content_sha256"
                    if local
                    else "identical_raw_content_sha256"
                ),
                (
                    "Attached local documents have an identical normalized SHA-256; this does not establish URL origin or truth."
                    if local
                    else "Provider-supplied raw content has an identical normalized SHA-256; this does not establish truth or publisher ownership."
                ),
                hashes,
            )
        else:
            add_relation(
                evidence_ids,
                IndependenceStatus.POSSIBLE_SHARED_ORIGIN,
                "identical_search_snippet_sha256",
                "Provider snippets have identical normalized SHA-256; snippets alone do not confirm a common original page.",
                hashes,
            )

    for evidence_ids in by_host.values():
        add_relation(
            evidence_ids,
            IndependenceStatus.SAME_PUBLISHER,
            "same_exact_hostname",
            "Records use the same exact host; this is a site-level signal, not a corporate-ownership inference.",
        )

    for publisher, evidence_ids in by_publisher.items():
        hostnames = {
            identities[identifier].parsed_hostname
            for identifier in evidence_ids
        }
        if len(hostnames) > 1:
            add_relation(
                evidence_ids,
                IndependenceStatus.POSSIBLE_SHARED_ORIGIN,
                "matching_provider_publisher_label",
                "Provider-supplied publisher labels match across hosts; ownership and common origin remain unverified.",
            )

    components: dict[str, set[str]] = defaultdict(set)
    for identifier in identifiers:
        components[find(identifier)].add(identifier)

    groups: list[SourceIndependenceGroup] = []
    assessments: dict[str, EvidenceIndependence] = {}
    for evidence_ids in sorted(
        components.values(),
        key=lambda items: sorted(items)[0],
    ):
        related = [
            relation
            for relation in relations
            if relation.evidence_ids.issubset(evidence_ids)
        ]
        if related:
            status = max(
                (relation.status for relation in related),
                key=_RELATION_PRIORITY.__getitem__,
            )
            signals = list(dict.fromkeys(relation.signal for relation in related))
            notes = list(dict.fromkeys(relation.note for relation in related))
        else:
            status = IndependenceStatus.INDEPENDENCE_UNKNOWN
            signals = []
            notes = [
                "No affirmative origin relationship was available; different domains are not assumed independent."
            ]

        group_id = str(
            uuid5(
                NAMESPACE_URL,
                "sach-check-source-group:" + ":".join(sorted(evidence_ids)),
            )
        )
        hashes = {
            identifier: content_hash_by_id[identifier]
            for identifier in sorted(evidence_ids)
            if identifier in content_hash_by_id
        }
        group = SourceIndependenceGroup(
            group_id=group_id,
            evidence_ids=sorted(evidence_ids),
            status=status,
            signals=signals,
            content_hashes=hashes,
            notes=notes,
        )
        groups.append(group)
        for identifier in evidence_ids:
            assessments[identifier] = EvidenceIndependence(
                group_id=group_id,
                status=status,
            )
    return groups, assessments


def _content_digest(content: str) -> str:
    normalized = " ".join(content.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _normalized_label(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip().casefold()
