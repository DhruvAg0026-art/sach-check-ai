import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  FlaskConical,
  ShieldCheck,
  Wrench,
  ChartNoAxesColumn,
  RefreshCw,
} from 'lucide-react'
import type { Operation, Info, Job } from './api'
import { StatusMark } from './StatusMark'
export const names = {
  arena: 'AI Arena',
  verification: 'Verification',
  repair: 'Answer repair',
  benchmark: 'Benchmark',
}
export const icons = {
  arena: FlaskConical,
  verification: ShieldCheck,
  repair: Wrench,
  benchmark: ChartNoAxesColumn,
}
export const words = (s?: string | null) => s?.replaceAll('_', ' ') || 'N/A'
export const short = (s: string) => s.slice(0, 10)
export function Tag({ value }: { value?: string | null }) {
  const tone = ['completed', 'success', 'online', 'supported', 'grounded', 'passed'].includes(
    value ?? '',
  )
    ? 'good'
    : ['failed', 'offline', 'contradicted', 'rejected'].includes(value ?? '')
      ? 'bad'
      : ['partial', 'cancelling', 'not_verified', 'human_review_required', 'inconclusive'].includes(
            value ?? '',
          )
        ? 'warn'
        : ''
  return <span className={'tag ' + tone}>{words(value)}</span>
}
export function Title({ title, sub, children }: { title: string; sub?: string; children?: ReactNode }) {
  return (
    <div className="spread title">
      <div>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      {children}
    </div>
  )
}
export function State({
  q,
}: {
  q: { isPending: boolean; error: Error | null; refetch: () => unknown }
}) {
  if (q.error)
    return (
      <div role="alert" className="alert">
        {q.error.message}{' '}
        <button type="button" className="link" onClick={() => q.refetch()}>
          <RefreshCw />
          Retry
        </button>
      </div>
    )
  return q.isPending ? <p className="loading-state" role="status"><StatusMark state="running" /> Loading…</p> : null
}
export function RowIcon({ kind }: { kind: Operation }) {
  const Icon = icons[kind]
  return (
    <span className={'tile ' + kind}>
      <Icon />
    </span>
  )
}
export function ReportRows({ items, jobs = [] }: { items: Info[]; jobs?: Job[] }) {
  return items.length ? (
    <div>
      {items.map((r) => {
        const job = jobs.find((j) => j.report_ids?.includes(r.report_id))
        return (
          <Link className="listrow" key={r.report_id} to={'/reports/' + r.report_id}>
            <RowIcon kind={r.operation} />
            <div className="grow">
              <strong>{names[r.operation]}</strong>
              <small>
                {job
                  ? (job.mode === 'saved' ? 'Reopened · ' : '') +
                    new Date(job.created_at).toLocaleString() +
                    ' · ' +
                    job.mode
                  : 'Stored report'}
              </small>
            </div>
            <code>{short(r.report_id)}</code>
            <ArrowRight />
          </Link>
        )
      })}
    </div>
  ) : (
    <p className="empty">No reports available for this selection.</p>
  )
}
export function JobRows({ items }: { items: Job[] }) {
  return items.length ? (
    <div>
      {items.map((j) => (
        <Link className="listrow" key={j.job_id} to={'/jobs/' + j.job_id}>
          <RowIcon kind={j.operation} />
          <div className="grow">
            <strong>
              {names[j.operation]} · {j.mode}
            </strong>
            <small>
              {new Date(j.created_at).toLocaleString()} · {short(j.job_id)}
            </small>
          </div>
          <Tag value={j.status} />
          <ArrowRight />
        </Link>
      ))}
    </div>
  ) : (
    <div className="empty">
      <strong>No jobs in this session</strong>
      <p>Run a mock experiment to see its progress here.</p>
    </div>
  )
}
export function ordered(items: Info[], jobs: Job[]) {
  const byId = new Map(items.map((i) => [i.report_id, i]))
  const order = new Set([...jobs.flatMap((j) => j.report_ids ?? []), ...byId.keys()])
  return Array.from(order, (k) => byId.get(k)).filter((r): r is Info => !!r)
}
