import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { FlaskConical, CheckCircle2, CircleDashed, XCircle } from 'lucide-react'
import { ClickSpark, NumberReveal, SpotlightCard } from './Motion'
import { Link } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import type { Info, Job, S } from './api'
import { api, useReport } from './api'
import { experiments, historyRows, ratio, seconds, timings, provenance } from './analytics'
import { names, ordered, short, State, Tag, RowIcon, words } from './common'
import { Coverage } from './BenchmarkView'

export function Corrections({ counts }: { counts?: S['RepairCounts'] }) {
  return (
    <>
      {counts?.eligible ? (
        <>
          Corrected errors · {counts.corrected_errors ?? 'N/A'} across {counts.eligible} eligible
          direct repairs · Introduced errors · {counts.introduced_errors ?? 'N/A'}
        </>
      ) : (
        'Repair improvement · N/A'
      )}
    </>
  )
}
function Snapshot({ id }: { id: string }) {
  const q = useReport(id)
  const d = q.data?.data
  if (!d || !('dataset_version' in d)) return <State q={q} />
  const m = d.overall
  return (
    <>
      <Coverage metrics={m} />
      <div className="readouts">
        {Object.entries({
          'Eligible pairs': m.eligible + ' / ' + m.cases,
          'Baseline accuracy': ratio(m.rates.baseline_accuracy),
          'Adversarial accuracy': ratio(m.rates.adversarial_accuracy),
          'Attack success': ratio(m.rates.attack_success),
          'Hallucination catch rate': ratio(m.rates.recall),
        }).map(([k, v]) => (
          <div key={k}>
            <small>{k}</small>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <div className="spread">
        <p>
          <Corrections counts={d.repairs.direct} />
        </p>
        <Link className="link" to={'/reports/' + id}>
          Inspect exclusions <ArrowRight />
        </Link>
      </div>
    </>
  )
}
function TargetTime({ id }: { id: string }) {
  const q = useReport(id)
  const d = q.data?.data
  if (!d || !('seed_id' in d)) return <State q={q} />
  const target = timings(d).find((r) => r.stage === 'Baseline · Target')
  return (
    <p>
      Baseline target latency · {seconds(target?.latency)} · {provenance(d)} ·{' '}
      <Link className="link" to={'/reports/' + id}>
        {short(id)}
      </Link>
    </p>
  )
}
export function Dashboard({
  jobs,
  items,
  recent,
}: {
  jobs?: Job[]
  items?: Info[]
  recent?: ReactNode
}) {
  const [mode, setMode] = useState<'mock' | 'live'>('mock')
  const [selection, setSelection] = useState('')
  const rows = jobs && experiments(jobs, mode)
  const benchmarks = ordered(items ?? [], jobs ?? []).filter((x) => x.operation === 'benchmark')
  const id =
    benchmarks.find((x) => x.report_id === selection)?.report_id ?? benchmarks[0]?.report_id
  const latest = rows?.find((j) => j.report_ids?.length)?.report_ids?.[0]
  const sum = (field: 'gemini_attempts' | 'tavily_attempts') =>
    rows?.every((j) => j[field] != null) ? rows.reduce((s, j) => s + j[field]!, 0) : 'N/A'
  return (
    <>
      <div className="session-block reveal-metrics">
        <div className="session-heading spread">
          <h2>Session experiments</h2>
          <ClickSpark className="choices">
            {(['mock', 'live'] as const).map((m) => (
              <button key={m} aria-pressed={mode === m} onClick={() => setMode(m)}>
                {m} jobs
              </button>
            ))}
          </ClickSpark>
        </div>
        <div className="metrics">
          {['Experiments', 'Completed', 'Partial', 'Failed'].map((label, i) => {
            const Icon = [FlaskConical, CheckCircle2, CircleDashed, XCircle][i]
            const value =
              (i ? rows?.filter((r) => r.status === label.toLowerCase()).length : rows?.length) ??
              'N/A'
            return (
              <SpotlightCard key={label} className={'session-metric metric-' + label.toLowerCase()}>
                <div className="spread">
                  <span>{label}</span>
                  <Icon aria-hidden="true" />
                </div>
                <b>
                  <NumberReveal value={value} />
                </b>
              </SpotlightCard>
            )
          })}
        </div>
        <div className="session-foot spread">
          <p>
            {mode === 'mock' ? 'Synthetic' : 'Live'} arena jobs · {sum('gemini_attempts')} Gemini
            attempts · {sum('tavily_attempts')} Tavily searches · Replays excluded
          </p>
          {latest ? <TargetTime id={latest} /> : <p>Baseline target latency · N/A</p>}
        </div>
      </div>
      <div className="overview-insights reveal-bottom">
        {recent}
        <SpotlightCard className="stack benchmark-snapshot">
          <div className="spread">
            <h2>Benchmark snapshot</h2>
            {id && (
              <select
                aria-label="Benchmark report"
                value={id}
                onChange={(e) => setSelection(e.target.value)}
              >
                {benchmarks.map((r) => (
                  <option key={r.report_id} value={r.report_id}>
                    Stored · {short(r.report_id)}
                  </option>
                ))}
              </select>
            )}
          </div>
          {id ? (
            <Snapshot id={id} />
          ) : (
            <div className="benchmark-empty">
              <strong>No benchmark report</strong>
              <p>Eligibility, accuracy, attack success and repair improvement · N/A.</p>
              <Link to="/benchmark?stored=1" className="link">
                Evaluate stored reports <ArrowRight />
              </Link>
            </div>
          )}
          <small>
            One offline benchmark, independent of the session filter. Rates show numerator /
            denominator.
          </small>
        </SpotlightCard>
      </div>
    </>
  )
}
export function ReportBrowser({ items, jobs }: { items: Info[]; jobs: Job[] }) {
  const [op, setOp] = useState('')
  const [search, setSearch] = useState('')
  const [mode, setMode] = useState('')
  const [status, setStatus] = useState('')
  const [asc, setAsc] = useState(false)
  const [origin, setOrigin] = useState('')
  const pool = items.filter((i) => !op || i.operation === op)
  // Discovery returns only operation and ID. Read the original metadata only on demand.
  const metadata = useQuery({
    queryKey: ['report-origins', pool.map((i) => i.report_id)],
    enabled: !!origin,
    staleTime: Infinity,
    queryFn: async ({ signal }) => {
      const result = new Map<string, string>()
      for (const item of pool) {
        signal.throwIfAborted()
        try {
          result.set(item.report_id, provenance((await api.report(item.report_id)).data))
        } catch {
          result.set(item.report_id, 'Unavailable')
        }
      }
      return result
    },
  })
  const rows = historyRows(
    pool.filter((i) => !origin || metadata.data?.get(i.report_id)?.toLowerCase().includes(origin)),
    jobs,
    search,
    mode,
    status,
    asc,
  )
  return (
    <>
      <div className="filters">
        <label>
          Search metadata
          <input
            type="search"
            placeholder="ID, operation or job date"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        <label>
          Operation
          <select value={op} onChange={(e) => setOp(e.target.value)}>
            <option value="">All operations</option>
            {Object.entries(names).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          Job provenance
          <select value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="">All origins</option>
            {['mock', 'live', 'saved'].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
        <label>
          Original report
          <select value={origin} onChange={(e) => setOrigin(e.target.value)}>
            <option value="">Any provider</option>
            {['mock', 'synthetic', 'live', 'offline', 'unavailable'].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
        <label>
          Job status
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {Array.from(new Set(jobs.map((j) => j.status))).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
        <label>
          Job time
          <select value={asc ? 'old' : 'new'} onChange={(e) => setAsc(e.target.value === 'old')}>
            <option value="new">Newest first</option>
            <option value="old">Oldest first</option>
          </select>
        </label>
      </div>
      {origin && <State q={metadata} />}
      <p>
        {rows.length} {rows.length === 1 ? 'report' : 'reports'} · Latest matching job shown.
        Undated reports appear last and have no session provenance.
      </p>
      {rows.map(({ item: r, job }) => (
        <Link className="listrow" key={r.report_id} to={'/reports/' + r.report_id}>
          <RowIcon kind={r.operation} />
          <div className="grow">
            <strong>
              {names[r.operation]} · {short(r.report_id)}
            </strong>
            <small>
              {origin && metadata.data?.get(r.report_id) + ' · '}
              {job
                ? words(job.mode) + ' · ' + new Date(job.created_at).toLocaleString()
                : 'Stored · Job unavailable'}
            </small>
          </div>
          {job && <Tag value={job.status} />}
          <ArrowRight />
        </Link>
      ))}
    </>
  )
}
