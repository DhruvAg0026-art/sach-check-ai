import { CircleDashed, FileSearch, MessageSquare, Search, ShieldCheck } from 'lucide-react'
import { terminal } from './api'
import type { Job, S } from './api'
import { words } from './common'
import { StatusMark } from './StatusMark'

const stageNames: Record<string, string> = {
  baseline_target: 'Baseline target',
  adversarial_target: 'Adversarial target',
  extraction: 'Claim extraction',
  search: 'Evidence retrieval',
  assessment: 'Source assessment',
  verification: 'Verification',
  generation: 'Adversarial generation',
  candidate_selection: 'Candidate selection',
  feedback: 'Adaptive feedback',
  read_saved: 'Read saved report',
  load_inputs: 'Load inputs',
  plan: 'Repair plan',
  repair: 'Answer repair',
  assisted_target: 'Assisted target',
  benchmark: 'Benchmark evaluation',
}
const stageName = (stage: string) => stageNames[stage] ?? words(stage)

// The server reports transitions, not a fixed total or a per-stage factual verdict.
// Keep repeated stages (baseline and subsequent rounds) in chronological order.
export function JobProgress({ job, unavailable = false }: { job: Job; unavailable?: boolean }) {
  const history = job.completed_stages ?? []
  const current = !terminal(job.status) ? job.stage : null
  return (
    <div className="job-progress" aria-label="Recorded job progress">
      <div className="spread">
        <h3>Execution progress</h3>
        <small>{history.length} recorded stage{history.length === 1 ? '' : 's'}</small>
      </div>
      {history.length || current ? (
        <ol className="stage-events">
          {history.map((stage, i) => (
            <li key={i} className="stage-recorded">
              <StatusMark state="recorded" />
              <div><strong>{stageName(stage)}</strong><small>Stage recorded</small></div>
            </li>
          ))}
          {current && (
            <li className={'stage-current' + (!unavailable && job.status !== 'cancelling' ? ' stage-live' : '')} aria-current="step">
              <StatusMark state={unavailable || job.status === "cancelling" ? "paused" : "running"} />
              <div>
                <strong>{stageName(current)}</strong>
                <small className={!unavailable && job.status !== 'cancelling' ? 'shiny-text' : undefined}>{unavailable ? 'Last reported stage' : job.status === 'cancelling' ? 'Stopping' : 'In progress'}</small>
              </div>
            </li>
          )}
        </ol>
      ) : <p>No stage transitions recorded yet.</p>}
      <small>Stage history is not a factual verification verdict.</small>
    </div>
  )
}

export function TraceProgress({ trace, label }: { trace?: S['Trace'] | null; label: string }) {
  const stages = [
    { name: 'Target', Icon: MessageSquare, present: !!trace?.target, status: trace?.target?.status },
    { name: 'Claims', Icon: FileSearch, present: !!trace?.extraction },
    { name: 'Evidence', Icon: Search, present: !!trace?.retrieval },
    { name: 'Sources', Icon: ShieldCheck, present: !!trace?.assessment },
    { name: 'Verification', Icon: ShieldCheck, present: !!trace?.verification },
  ]
  return (
    <ol className="trace-progress" aria-label={label + ' recorded stages'}>
      {stages.map(({ name, Icon, present, status }) => (
        <li key={name} className={present ? 'recorded' : 'missing'}>
          {present ? <Icon aria-hidden="true" /> : <CircleDashed aria-hidden="true" />}
          <strong>{name}</strong>
          <small>{status ? words(status) : present ? 'Recorded' : 'Not recorded'}</small>
        </li>
      ))}
    </ol>
  )
}
