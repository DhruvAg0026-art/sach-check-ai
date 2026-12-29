import { useState } from 'react'
import { ExternalLink, GitFork } from 'lucide-react'
import { claimRows, review } from './analytics'
import type { ClaimRow } from './analytics'
import type { S } from './api'
import { Tag, words, short } from './common'

export function safeLink(url: string) {
  try {
    const parsed = new URL(url)
    if (['https:', 'http:'].includes(parsed.protocol) && !parsed.username && !parsed.password)
      return parsed.href
  } catch {
    return
  }
}
type Assessment = S['SourceCredibilityAssessment']
type Group = S['SourceIndependenceGroup']
type Judgment = S['VerifiedEvidenceJudgment']
function Source({ a, j, group }: { a: Assessment; j?: Judgment; group?: Group }) {
  const e = a.upstream_evidence,
    c = j?.citation,
    registry = a.registry_match
  const url = e.original_url || e.canonical_url
  const href = safeLink(url)
  return (
    <article className="source">
      <div className="source-header">
        <div>
          <strong>{e.source_hostname || 'Domain unavailable'}</strong>
          {href ? (
            <a className="source-title link" href={href} target="_blank" rel="noopener noreferrer nofollow">
              {e.source_title || 'Open original source'} <ExternalLink aria-hidden="true" />
            </a>
          ) : <small>{e.source_title || 'Source link unavailable'}</small>}
        </div>
        <Tag value={j?.relationship ?? 'unknown'} />
      </div>
      <div className="source-facts">
        <div><small>Credibility tier</small><Tag value={a.credibility_tier} /></div>
        <div><small>Original page</small><Tag value={e.original_source_verified ? 'verified' : 'not established'} /></div>
        <div><small>Independence</small><Tag value={group?.status ?? 'unknown'} /></div>
      </div>
      <p>{j?.explanation ?? 'No recorded evidence relationship.'}</p>
      {c?.cited_passage && (
        <div className="source-quote">
          <small>Recorded citation</small>
          <blockquote>{c.cited_passage}</blockquote>
        </div>
      )}
      <p>
        Citation · {c?.status === 'redacted' ? 'Offsets withheld after redaction' : words(c?.status)} · Offsets {c?.source_start_offset ?? 'N/A'} –{' '}
        {c?.source_end_offset ?? 'N/A'}
      </p>
      <p>
        Content · {words(c?.source_content_type ?? e.source_content_type)} ·{' '}
        {words(c?.source_content_origin ?? e.source_content_origin)}
      </p>
      {(!e.original_source_verified || e.source_content_type === 'search_snippet') && (
        <p className="warn">A stored excerpt cannot establish the full original page.</p>
      )}
      <details>
        <summary>Source details · {short(a.evidence_id)}</summary>
        {href ? (
          <a className="link" href={href} target="_blank" rel="noopener noreferrer nofollow">
            {url}
            <ExternalLink />
          </a>
        ) : (
          <p>Link unavailable</p>
        )}
        {e.search_snippet && <blockquote>Stored snippet · {e.search_snippet}</blockquote>}
        <dl>
          <dt>Page verified</dt>
          <dd>{e.original_source_verified ? 'Yes' : 'Not established'}</dd>
          <dt>Jurisdiction</dt>
          <dd>{e.applicable_jurisdiction ?? registry.jurisdiction ?? 'N/A'}</dd>
          <dt>Policy version</dt>
          <dd>{e.policy_version ?? 'N/A'}</dd>
          <dt>Effective</dt>
          <dd>{e.effective_date ?? 'N/A'}</dd>
          <dt>Registry</dt>
          <dd>
            {words(registry.status)} · {words(registry.registry_review_status)}
          </dd>
          <dt>Credibility</dt>
          <dd>
            {words(a.source_category)} ·{' '}
            {a.credibility_tier_reasons?.join(' · ') || 'No reasons recorded'}
          </dd>
          <dt>Group</dt>
          <dd>{a.independence_group_id}</dd>
          <dt>Independence</dt>
          <dd>
            {words(group?.status)} {group?.requires_human_review && '· Review required'}
          </dd>
        </dl>
        <p>
          {[
            ...(group?.signals ?? []),
            ...(group?.notes ?? []),
            ...(a.warnings ?? []),
            ...(c?.integrity_issues ?? []),
          ]
            .map(words)
            .join(' · ')}
        </p>
        <p>
          A registry match describes the publisher. Different domains alone do not establish independent
          evidence.
        </p>
      </details>
    </article>
  )
}
function Inspect({
  row,
  assessment,
}: {
  row: ClaimRow
  assessment?: S['SourceAssessmentReport'] | null
}) {
  const { claim: c, result: r } = row
  const sources = new Map<string, Assessment>()
  for (const a of [...(assessment?.assessments ?? []), ...(r?.source_evidence_assessments ?? [])])
    if (a.claim_id === row.id) sources.set(a.evidence_id, a)
  for (const j of r?.judgments ?? []) sources.set(j.evidence_id, j.source_assessment)
  function source(id: string) {
    const a = sources.get(id)
    return a ? (
      <Source
        key={id}
        a={a}
        j={r?.judgments?.find((j) => j.evidence_id === id)}
        group={assessment?.independence_groups?.find((g) => g.group_id === a.independence_group_id)}
      />
    ) : (
      <p key={id}>Evidence {short(id)} unavailable</p>
    )
  }
  return (
    <div className="stack">
      <div>
        <small>
          Atomic claim · {words(c?.category)} · {words(c?.claim_language)}
        </small>
        <strong>{c?.claim_text ?? 'Claim unavailable'}</strong>
        {c && 'source_quote' in c && (
          <>
            <blockquote>{c.source_quote}</blockquote>
            <p>
              Response quote · {words(c.source_span_status)} · Offsets {c.source_start_offset ?? 'N/A'} –{' '}
              {c.source_end_offset ?? 'N/A'}
            </p>
          </>
        )}
        <p>
          Grounding · {words(r?.source_span_grounding_status)} · Extraction review · {words(review(row))}
        </p>
      </div>
      <div className="line">
        Provisional <Tag value={r?.provisional_verdict} /> Factual <Tag value={r?.factual_verdict} />
      </div>
      {!r ? (
        <p>Verification unavailable for this claim.</p>
      ) : (
        <>
          {(r.skipped_reason || r.provider_error_category) && (
            <div className="alert">{words(r.provider_error_category ?? r.skipped_reason)}</div>
          )}
          <div>
            {r.exploratory && <Tag value="exploratory" />}{' '}
            {r.factual_verdict === 'not_verified' && (
              <span className="warn">Human review needed before factual use.</span>
            )}
            {r.decision_reasons?.map((s, i) => (
              <p key={i}>{words(s)}</p>
            ))}
            {r.warnings?.map((s, i) => (
              <p className="warn" key={i}>
                {s}
              </p>
            ))}
          </div>
        </>
      )}
      <div className="tree">
        <h3 className="line">
          <GitFork />
          Linked evidence · {sources.size}
        </h3>
        {Array.from(sources.keys(), source)}
        {!sources.size && <p>No assessed sources available.</p>}
      </div>
      <details className="conflict">
        <summary>Conflict inspector · {r?.conflicts?.length ?? 'N/A'}</summary>
        {!r?.conflicts?.length && (
          <p>No recorded conflicts available. Agreement has not been established.</p>
        )}
        {r?.conflicts?.map((conflict) => (
          <article key={conflict.conflict_id}>
            <Tag value={conflict.category} />
            <p>{conflict.description}</p>
            <div className="evidence-pair">{conflict.evidence_ids.map(source)}</div>
            <h3>Resolution · {words(conflict.resolution)}</h3>
            {conflict.resolution_basis?.map((s, i) => (
              <p key={i}>{words(s)}</p>
            ))}
            {conflict.requires_human_review && <p className="warn">Human review required</p>}
          </article>
        ))}
      </details>
    </div>
  )
}
const fields = [
  ['Classification', (x: ClaimRow) => x.claim?.category],
  ['Provisional verdict', (x: ClaimRow) => x.result?.provisional_verdict],
  ['Review status', review],
] as const
export function Claims({
  data,
  extraction,
  assessment,
}: {
  data?: S['VerificationReport'] | null
  extraction?: S['ClaimExtractionReport'] | null
  assessment?: S['SourceAssessmentReport'] | null
}) {
  const [filters, setFilters] = useState<Record<string, string>>({})
  const [selection, setSelection] = useState('')
  const rows = claimRows(data, extraction)
  const visible = rows.filter((row) =>
    fields.every(([label, read]) => !filters[label] || filters[label] === (read(row) ?? 'unavailable')),
  )
  const selected = visible.find((row) => row.id === selection) ?? visible[0]
  if (!rows.length) return <p>No extracted or verified claims available.</p>
  const counts = new Map<string, number>()
  for (const row of visible) {
    const key = row.result?.provisional_verdict ?? 'unavailable'
    counts.set(key, (counts.get(key) ?? 0) + 1)
  }
  return (
    <div className="stack claims">
      <div>
        <h3>
          Claim inspector · {visible.length} of {rows.length}
        </h3>
        <p>
          Provisional distribution ·{' '}
          {Array.from(counts, ([k, n]) => words(k) + ' ' + n).join(' · ') || 'No matches'}
        </p>
      </div>
      <div className="filters">
        {fields.map(([label, read]) => (
          <label key={label}>
            {label}
            <select
              value={filters[label] ?? ''}
              onChange={(e) => setFilters({ ...filters, [label]: e.target.value })}
            >
              <option value="">All</option>
              {Array.from(new Set(rows.map((row) => read(row) ?? 'unavailable'))).map((v) => (
                <option key={v} value={v}>
                  {words(v)}
                </option>
              ))}
            </select>
          </label>
        ))}
      </div>
      {selected ? (
        <>
          <label>
            Inspect claim
            <select value={selected.id} onChange={(e) => setSelection(e.target.value)}>
              {visible.map((row, i) => (
                <option key={row.id} value={row.id}>
                  {i + 1} · {row.claim?.claim_text ?? row.id}
                </option>
              ))}
            </select>
          </label>
          <Inspect key={selected.id} row={selected} assessment={assessment} />
        </>
      ) : (
        <p>No claim matches all three filters.</p>
      )}
    </div>
  )
}
