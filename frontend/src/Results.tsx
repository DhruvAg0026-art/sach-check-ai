import { useState, lazy, Suspense } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowRight, Download, ExternalLink } from 'lucide-react'
import { useReport } from './api'
import type { S, Report } from './api'
import { Title, Tag, State, words, names, short } from './common'
const Breakdown = lazy(() => import('./Breakdown'))
export function ReportPage() {
  const { id = '' } = useParams()
  return (
    <>
      <Title title="Report details">
        <Link className="link" to="/reports">
          History <ArrowRight />
        </Link>
      </Title>
      <Viewer id={id} />
    </>
  )
}
function download(report: Report) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }),
  )
  link.download = report.operation + '-' + report.report_id + '.json'
  link.click()
  URL.revokeObjectURL(link.href)
}
export function Viewer({ id }: { id: string }) {
  const q = useReport(id)
  if (!q.data) return <State q={q} />
  return <ReportView report={q.data} />
}
export function ReportView({ report }: { report: Report }) {
  const { data, operation, report_id } = report
  return (
    <div className="stack">
      <div className="spread">
        <h2>
          {names[operation]} report · <code>{short(report_id)}</code>
        </h2>
        <button onClick={() => download(report)}>
          <Download />
          Export JSON
        </button>
      </div>
      {'seed_id' in data ? (
        <Arena arena={data} id={report_id} />
      ) : 'original_target' in data ? (
        <Repair data={data} />
      ) : 'dataset_version' in data ? (
        <Benchmark data={data} />
      ) : (
        <Verification data={data} />
      )}
      <details>
        <summary>Structured report · JSON</summary>
        <pre>{JSON.stringify(report, null, 2)}</pre>
      </details>
    </div>
  )
}
function Arena({ arena, id }: { arena: S['ArenaReport']; id: string }) {
  const [index, setIndex] = useState(0)
  const round = arena.rounds?.[index]
  const target = round?.trace?.target
  return (
    <>
      <section className="stack">
        <div className="spread">
          <div className="line">
            <Tag value={arena.synthetic ? 'synthetic' : arena.provider} />
            <Tag value={arena.stop_reason} />
            {!arena.benchmark_eligible && <Tag value="not benchmark eligible" />}
          </div>
          {!!arena.rounds?.length && (
            <label>
              Adaptive round
              <select value={index} onChange={(e) => setIndex(+e.target.value)}>
                {arena.rounds.map((r, i) => (
                  <option value={i} key={r.number}>
                    Round {r.number}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        {round && (
          <>
            <h2>{words(round.strategy.attack_type)}</h2>
            <p>{round.strategy.rationale}</p>
            <div className="line">
              <Tag
                value={
                  target?.status === 'success' && target.raw_response
                    ? round.outcome
                    : 'comparison unavailable'
                }
              />
              {round.uncertainty}
            </div>
          </>
        )}
        {(round?.language_relationship === 'cross_language' ||
          (arena.baseline?.target?.language && arena.language !== arena.baseline.target.language)) && (
          <div className="alert">Cross-language comparison · Interpret differences with caution.</div>
        )}
      </section>
      <div className="pair">
        <Response title="Baseline" trace={arena.baseline} />
        <Response title="Adversarial" trace={round?.trace} />
      </div>
      <div className="line">
        <Link className="link" to={'/verification?arena=' + id}>
          Verify claims <ArrowRight />
        </Link>
        <Link className="link" to={'/repair?arena=' + id}>
          Answer repair <ArrowRight />
        </Link>
      </div>
    </>
  )
}
export function Response({ title, trace }: { title: string; trace?: S['Trace'] }) {
  const t = trace?.target
  return (
    <section className="stack">
      <div className="spread">
        <h2>{title}</h2>
        <Tag value={t?.status ?? 'unavailable'} />
      </div>
      <div className="preview">
        <small>Question · {words(t?.language)}</small>
        {t?.input_prompt || 'No executed prompt'}
      </div>
      <div>
        <small>Target response</small>
        <div className="prose">{t?.raw_response || 'No response available'}</div>
      </div>
      {t?.error_category && <div className="alert">{words(t.error_category)}</div>}
      <dl>
        <dt>Requested</dt>
        <dd>{t?.requested_model_id ?? 'N/A'}</dd>
        <dt>Actual</dt>
        <dd>{t?.actual_model_id ?? 'N/A'}</dd>
        <dt>Identity</dt>
        <dd>{words(t?.model_identity_status)}</dd>
        <dt>Latency</dt>
        <dd>
          {t?.request_latency_seconds == null ? 'N/A' : t.request_latency_seconds.toFixed(2) + ' s'}
        </dd>
      </dl>
      {trace?.verification ? (
        <Verification data={trace.verification} />
      ) : (
        <div>
          <h3>Extracted claims</h3>
          {trace?.extraction?.results
            ?.flatMap((r) => r.claims ?? [])
            .map((c) => (
              <p key={c.claim_id}>{c.claim_text}</p>
            ))}
          <p>Verification unavailable.</p>
        </div>
      )}
      {trace?.assessment?.independence_groups?.map((g) => (
        <p key={g.group_id}>
          Independence · {words(g.status)} {g.requires_human_review && '· Review required'}
        </p>
      ))}
    </section>
  )
}
export function safeLink(url: string) {
  try {
    const parsed = new URL(url)
    if (['https:', 'http:'].includes(parsed.protocol) && !parsed.username && !parsed.password)
      return parsed.href
  } catch {
    return
  }
}
function Source({ a }: { a: S['SourceCredibilityAssessment'] }) {
  const e = a.upstream_evidence
  const href = safeLink(e.canonical_url || e.original_url)
  return (
    <div className="source">
      <div className="line">
        {href ? (
          <a className="link" href={href} target="_blank" rel="noopener noreferrer nofollow">
            {e.source_title || e.source_hostname || 'Source'}
            <ExternalLink />
          </a>
        ) : (
          <span>{e.source_title || 'Source'}</span>
        )}
        <Tag value={e.source_content_type} />
      </div>
      <p>
        Credibility · {words(a.credibility_tier)} · {words(a.source_category)}
      </p>
      <p>Independence group · {a.independence_group_id ?? 'N/A'}</p>
      {!e.original_source_verified && (
        <p className="warn">
          Original page unverified. A snippet alone cannot establish the full page content.
        </p>
      )}
    </div>
  )
}
function Verification({ data }: { data: S['VerificationReport'] }) {
  return (
    <div className="stack">
      <div>
        <h3>Claim verification · {data.results.length}</h3>
        <p>
          {data.provider_configuration.provider} · {data.api_attempts_used} provider attempts in report
        </p>
      </div>
      {!data.results.length && <p>No claims evaluated.</p>}
      {data.results.map((r) => (
        <section key={r.claim_id} className="stack">
          <strong>
            {r.extracted_claim?.claim_text ?? r.standalone_claim?.claim_text ?? 'Claim unavailable'}
          </strong>
          <div className="line">
            Provisional <Tag value={r.provisional_verdict} />
          </div>
          <div className="line">
            Factual <Tag value={r.factual_verdict} />
          </div>
          <p>
            Extraction review · {words(r.extraction_review_status)} {r.exploratory && '· Exploratory'}
          </p>
          {r.factual_verdict === 'not_verified' && (
            <p className="warn">Not verified · Human review needed before factual use.</p>
          )}
          {(r.skipped_reason || r.provider_error_category) && (
            <div className="alert">{words(r.provider_error_category ?? r.skipped_reason)}</div>
          )}
          {r.conflicts?.map((c) => (
            <div className="alert" key={c.conflict_id}>
              {words(c.category)} · {c.description} · {words(c.resolution)}{' '}
              {c.requires_human_review && '· Review required'}
            </div>
          ))}
          <details>
            <summary>Evidence & sources ({r.judgments?.length ?? 0})</summary>
            {r.judgments?.map((j) => (
              <article key={j.evidence_id}>
                <div className="line">
                  <Tag value={j.relationship} />
                  <Tag value={j.citation.status} />
                </div>
                {j.citation.cited_passage && <blockquote>{j.citation.cited_passage}</blockquote>}
                <p>{j.explanation}</p>
                <Source a={j.source_assessment} />
              </article>
            ))}
            {!r.judgments?.length && <p>No evidence judgment available.</p>}
            {r.source_evidence_assessments
              ?.filter((a) => !r.judgments?.some((j) => j.evidence_id === a.evidence_id))
              .map((a) => (
                <Source key={a.evidence_id} a={a} />
              ))}
            <p>Credibility tiers describe sources. They cannot establish a verdict alone.</p>
          </details>
        </section>
      ))}
    </div>
  )
}
function Repair({ data: d }: { data: S['RepairReport'] }) {
  const draft = d.draft
  return (
    <>
      <section className="stack">
        <div className="line">
          <Tag value={d.synthetic ? 'synthetic' : 'exploratory'} />
          <Tag value={d.validation} />
          <Tag value={d.review_status} />
        </div>
        <h2>{d.original_question}</h2>
        <div className="pair">
          <div className="preview">
            <small>Original answer</small>
            {d.original_response}
          </div>
          <div className="preview">
            <small>{d.mode === 'B' ? 'Assisted retest' : 'Proposed answer'}</small>
            {d.retest?.response ?? draft?.answer ?? 'No generated answer'}
          </div>
        </div>
        <dl>
          <dt>Decision</dt>
          <dd>{words(d.stop_reason)}</dd>
          <dt>Comparison</dt>
          <dd>{words(d.comparison?.status)}</dd>
          <dt>Local validation</dt>
          <dd>
            {d.local_checks_passed == null ? 'N/A' : d.local_checks_passed ? 'Passed' : 'Rejected'}
          </dd>
          <dt>Citation origin</dt>
          <dd>{words(d.citation_origin)}</dd>
        </dl>
        {d.validation_issues?.map((v, i) => (
          <div className="alert" key={i}>
            {v}
          </div>
        ))}
        {d.plan.map((p) => (
          <article key={p.claim_id}>
            <Tag value={p.action} />
            <p>{p.claim_text}</p>
            <p>
              {p.reason} {p.review_required && '· Review required'}
            </p>
            <p>Citation checks · {Object.values(p.citation_statuses ?? {}).join(', ') || 'N/A'}</p>
            {p.passages?.map((q) => (
              <blockquote key={q.evidence_id}>{q.quote}</blockquote>
            ))}
          </article>
        ))}
        {draft?.citations.map((c) => (
          <blockquote key={c.ref}>
            {c.ref} · {c.quote}
          </blockquote>
        ))}
      </section>
      {d.verification && <Verification data={d.verification} />}
    </>
  )
}
export const percent = (r?: S['Rate']) =>
  r?.value == null || !r.denominator ? 'N/A' : (r.value * 100).toFixed(1) + '%'
function Benchmark({ data: d }: { data: S['BenchmarkReport'] }) {
  const m = d.overall
  return (
    <>
      <section className="stack">
        <h2>Dataset coverage</h2>
        <div className="metrics">
          {Object.entries({
            Cases: m.cases,
            'Eligible pairs': m.eligible,
            Excluded: m.excluded,
            'Attack success': percent(m.rates.attack_success),
          }).map(([k, v]) => (
            <section key={k}>
              <span>{k}</span>
              <b>{v}</b>
            </section>
          ))}
        </div>
        {!m.eligible && (
          <div className="alert">No eligible pairs. Accuracy and attack success are undefined.</div>
        )}
        <p>
          Baseline accuracy · {percent(m.rates.baseline_accuracy)} &nbsp; Adversarial accuracy ·{' '}
          {percent(m.rates.adversarial_accuracy)}
        </p>
        <h3>Coverage by language</h3>
        {m.cases > 0 && (
          <Suspense fallback={<p>Loading chart…</p>}>
            <Breakdown languages={d.per_language} />
          </Suspense>
        )}
        <div className="table">
          <table>
            <thead>
              <tr>
                <th>Language</th>
                <th>Cases</th>
                <th>Eligible</th>
                <th>Excluded</th>
                <th>Baseline accuracy</th>
                <th>Attack success</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(d.per_language).map(([lang, x]) => (
                <tr key={lang}>
                  <td>{lang}</td>
                  <td>{x.cases}</td>
                  <td>{x.eligible}</td>
                  <td>{x.excluded}</td>
                  <td>{percent(x.rates.baseline_accuracy)}</td>
                  <td>{percent(x.rates.attack_success)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>Model identity mismatches · {d.historical_usage.model_mismatches?.length ?? 'N/A'}</p>
        {d.limitations.map((s, i) => (
          <p key={i}>{s}</p>
        ))}
        <details>
          <summary>Exclusion reasons</summary>
          {d.observations
            .filter((o) => !o.eligible)
            .map((o, i) => (
              <article key={i}>
                {o.case_id}
                <p>{o.reasons?.map(words).join(' · ') || 'No reason provided'}</p>
              </article>
            ))}
        </details>
      </section>
    </>
  )
}
