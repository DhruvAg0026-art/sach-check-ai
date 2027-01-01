import type { Info, Job, Report, S } from './api'
export const percent = (r?: S['Rate']) =>
  r?.value == null || !r.denominator ? 'N/A' : (r.value * 100).toFixed(1) + '%'
export const ratio = (r?: S['Rate']) =>
  r ? percent(r) + ' · ' + r.numerator + '/' + r.denominator : 'N/A'
export const seconds = (n?: number | null) => (n == null ? 'N/A' : n.toFixed(3) + ' s')
export function experiments(jobs: Job[], mode: 'mock' | 'live') {
  const unique = new Map<string, Job>()
  for (const job of jobs) {
    if (job.operation !== 'arena' || job.mode !== mode) continue
    const key = job.report_ids?.[0] ?? job.job_id
    if (!unique.has(key)) unique.set(key, job)
  }
  return Array.from(unique.values())
}
export function provenance(d: Report['data']) {
  if ('seed_id' in d) return d.synthetic ? 'Mock · synthetic' : 'Live · ' + d.provider
  if ('original_target' in d)
    return (
      (d.settings.provider === 'mock' ? 'Mock' : 'Live') +
      (d.synthetic ? ' · synthetic' : '') +
      ' · ' +
      d.settings.provider
    )
  if ('dataset_version' in d) return 'Offline benchmark'
  return d.provider_configuration.provider === 'mock'
    ? 'Mock · synthetic'
    : 'Live · ' + d.provider_configuration.provider
}
export function historyRows(
  items: Info[],
  jobs: Job[],
  search: string,
  mode: string,
  status: string,
  asc: boolean,
) {
  return items
    .map((item) => {
      const linked = jobs.filter((j) => j.report_ids?.includes(item.report_id))
      const match = linked.filter((j) => (!mode || mode === j.mode) && (!status || j.status === status))
      const job = match[0]
      const searchable = [
        item.operation,
        item.report_id,
        job?.job_id,
        job?.mode,
        job?.status,
        job?.created_at,
      ]
        .join(' ')
        .toLowerCase()
      return {
        item,
        job,
        visible: ((!mode && !status) || !!job) && searchable.includes(search.trim().toLowerCase()),
      }
    })
    .filter((x) => x.visible)
    .sort((a, b) => {
      if (!a.job || !b.job) return Number(!!b.job) - Number(!!a.job)
      return (Date.parse(a.job.created_at) - Date.parse(b.job.created_at)) * (asc ? 1 : -1)
    })
}
export function candidates(round: S['Round']) {
  const g = round.generation
  return [
    ...(g?.accepted_prompts ?? []),
    ...(g?.needs_review_prompts ?? []),
    ...(g?.rejected_prompts ?? []),
  ]
}
export type ClaimRow = {
  id: string
  claim?: S['ExtractedClaim-Output'] | S['StandaloneClaim']
  result?: S['ClaimVerificationResult']
}
export function claimRows(
  report?: S['VerificationReport'] | null,
  extraction?: S['ClaimExtractionReport'] | null,
) {
  const rows = new Map<string, ClaimRow>()
  for (const input of extraction?.results ?? [])
    for (const claim of input.claims ?? []) rows.set(claim.claim_id, { id: claim.claim_id, claim })
  for (const result of report?.results ?? [])
    rows.set(result.claim_id, {
      id: result.claim_id,
      claim: result.extracted_claim ?? result.standalone_claim ?? rows.get(result.claim_id)?.claim,
      result,
    })
  return Array.from(rows.values())
}
export function review(row: ClaimRow) {
  return (
    row.result?.extraction_review_status ??
    (row.claim && 'review_status' in row.claim ? row.claim.review_status : null)
  )
}
export function mismatched(requested?: string | null, actual?: string | null) {
  return !!(
    requested &&
    actual &&
    requested.replace(/^models\//, '') !== actual.replace(/^models\//, '')
  )
}
export type Timing = {
  stage: string
  requested?: string | null
  actual?: string | null
  latency?: number | null
  attempts?: number
}
export function timings(data: Report['data']) {
  const rows: Timing[] = []
  function verification(report?: S['VerificationReport'] | null, prefix = '') {
    for (const r of report?.results ?? [])
      rows.push({
        stage: prefix + 'Verification',
        requested: r.verifier_requested_model_id,
        actual: r.verifier_actual_model_id,
        latency: r.request_latency_seconds,
        attempts: r.api_attempt_count,
      })
  }
  function trace(t: S['Trace'] | S['RepairReport'] | undefined, prefix: string) {
    if (!t) return
    if ('target' in t && t.target) {
      const a = t.target
      rows.push({
        stage: prefix + 'Target',
        requested: a.requested_model_id,
        actual: a.actual_model_id,
        latency: a.request_latency_seconds,
        attempts: a.api_attempt_count,
      })
    }
    for (const r of t.extraction?.results ?? []) {
      const m = r.extraction_model
      rows.push({
        stage: prefix + 'Extraction',
        requested: m.requested_model_id,
        actual: m.actual_model_id,
        latency: m.request_latency_seconds,
        attempts: m.api_attempt_count,
      })
    }
    if (!('original_target' in t) && t.retrieval)
      rows.push({
        stage: prefix + 'Search',
        latency: t.retrieval.total_request_latency_seconds,
        attempts: t.retrieval.api_attempts_used,
      })
    verification(t.verification, prefix)
  }
  if ('seed_id' in data) {
    trace(data.baseline, 'Baseline · ')
    for (const r of data.rounds ?? []) {
      const label = 'R' + r.number + ' · '
      const g = r.generation
      if (g) {
        const selected = candidates(r).find((p) => p.prompt_id === r.selected_prompt_id)
        rows.push({
          stage: label + 'Generation',
          requested:
            selected?.model_id ??
            candidates(r)[0]?.model_id ??
            g.failed_request_diagnostics?.[0]?.model_id,
          actual: r.reported_models?.generation,
          latency: g.request_duration_seconds,
          attempts: r.attempts?.generation ?? (data.synthetic ? 0 : undefined),
        })
        const semantic = candidates(r).flatMap(
          (p) => p.quality_validation?.semantic_request_diagnostics ?? [],
        )
        for (const diag of semantic)
          rows.push({
            stage: label + 'Semantic review',
            requested: diag.model_id,
            actual: r.reported_models?.semantic,
            latency: diag.request_duration_seconds,
            attempts: 1,
          })
      }
      trace(r.trace, label)
    }
  } else if ('original_target' in data) {
    if (data.requested_model_id)
      rows.push({
        stage: 'Repair',
        requested: data.requested_model_id,
        actual: data.actual_model_id,
        latency: data.generation_latency_seconds,
        attempts: data.attempts?.repair,
      })
    if (data.retest)
      rows.push({
        stage: 'Assisted retest',
        requested: data.retest.requested_model_id,
        actual: data.retest.actual_model_id,
        latency: data.retest.latency_seconds,
        attempts: data.attempts?.target,
      })
    trace(data, 'Recheck · ')
  } else if ('dataset_version' in data) {
    const u = data.historical_usage
    for (const key of new Set([
      ...Object.keys(u.latency_seconds ?? {}),
      ...Object.keys(u.attempts ?? {}),
    ]))
      rows.push({ stage: key, latency: u.latency_seconds?.[key], attempts: u.attempts?.[key] })
  } else verification(data)
  return rows
}
