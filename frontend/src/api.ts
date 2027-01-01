import { useQuery } from '@tanstack/react-query'
import type { components } from './contracts'
export type S = components['schemas']
export type Job = S['Job'] & Required<Pick<S['Job'], 'job_id' | 'status'>>
export type Info = S['ReportInfo']
export type Operation = Info['operation']
export type Mode = Job['mode']
export type Report = S['Report']
export type Cap = S['Capabilities']
export type Seed = S['SeedQuestion']
type Requests = {
  arena: S['ArenaRun']
  verification: S['TraceRun']
  repair: S['RepairRun']
  benchmark: S['BenchmarkRun']
}
export const terminal = (s: Job['status']) => ['completed', 'partial', 'failed', 'cancelled'].includes(s)
const messages: Record<string, string> = {
  live_disabled: 'Live execution is disabled on the server.',
  provider_not_configured: 'The server lacks the required provider configuration.',
  job_not_found: 'Job unavailable. The server may have restarted. Check report history.',
  report_not_found: 'Report unavailable. Refresh the report list.',
  unknown_seed: 'Question unavailable. Refresh the seed list.',
  queue_full: 'The job queue is full. Wait for a slot and try again.',
  provider_429: 'Provider rate limit reached (429).',
  provider_503: 'Provider unavailable (503).',
  provider_504: 'Provider timed out (504).',
  mode_mismatch: 'The selected report does not match this execution mode.',
  adversarial_execution_required: 'Choose a completed adversarial execution for assisted retesting.',
  incomplete_response: 'Incomplete target response. Processing stopped without retry.',
  incomplete_checkpoint: 'The checkpoint lacks complete results. No requests were replayed.',
  incomplete_verification: 'Verification did not cover all selected claims.',
  no_claims: 'No claims were extracted.',
  incomplete_trace: 'This execution has incomplete evidence.',
  budget_exhausted: 'The cumulative request budget is exhausted.',
  time_limit: 'Execution reached its time limit.',
  cancelled: 'Cancellation completed.',
  invalid_request: 'Check the input fields and selected limits.',
}
export const explain = (key: string) =>
  messages[key] ?? 'Operation could not finish. Check the job and any partial reports.'
export class ApiError extends Error {
  code: number
  constructor(code: number, message: string) {
    super(message)
    this.code = code
  }
}
async function request<T>(path: string, body?: object, method: 'POST' | 'PUT' = 'POST'): Promise<T> {
  let res: Response
  try {
    res = await fetch(
      '/api/v1' + path,
      body === undefined
        ? {}
        : {
            method,
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
          },
    )
  } catch {
    throw new ApiError(0, 'Backend unreachable. Start FastAPI and reconnect.')
  }
  const data = await res.json().catch(() => null)
  if (!res.ok || !data) {
    const fallback: Record<number, string> = {
      404: 'Resource unavailable.',
      422: messages.invalid_request,
      429: messages.queue_full,
      403: 'Live execution is disabled in the local backend.',
      409: 'The saved artifact changed or is not eligible. Reload the benchmark review and check the case status.',
      503: messages.provider_503,
    }
    throw new ApiError(
      res.status,
      Object.hasOwn(messages, data?.error)
        ? messages[data.error]
        : (fallback[res.status] ?? 'Backend unavailable. Check the local server and reconnect.'),
    )
  }
  return data
}
function id(value: string, size: number) {
  if (value.length !== size || !/^[a-f0-9]+$/.test(value)) throw new ApiError(422, 'Invalid identifier.')
  return value
}
export const api = {
  health: () => request<S['Health']>('/health'),
  capabilities: () => request<Cap>('/capabilities'),
  seeds: () => request<Seed[]>('/seeds'),
  seed: (key: string) => request<Seed>('/seeds/' + encodeURIComponent(key)),
  run: <K extends Operation>(kind: K, input: Requests[K] | S['Replay']) =>
    request<Job>('/' + kind + '/run', input),
  jobs: () => request<Job[]>('/jobs'),
  job: (key: string) => request<Job>('/jobs/' + id(key, 32)),
  cancel: (key: string) => request<Job>('/jobs/' + id(key, 32) + '/cancel', {}),
  reports: () => request<Info[]>('/reports'),
  report: (key: string) => request<Report>('/reports/' + id(key, 64)),
  benchmarkReviewCases: () => request<S['ReviewDashboard']>('/benchmark-review/cases'),
  benchmarkReviewMetrics: () => request<S['BenchmarkMetricsResponse']>('/benchmark-review/metrics'),
  saveAnswerReview: (caseId: string, body: S['AnswerSave']) =>
    request<{ file_sha256: string; status: string }>(
      '/benchmark-review/cases/' + encodeURIComponent(caseId) + '/answer', body, 'PUT'),
  saveClaimReview: (caseId: string, body: S['ClaimSave']) =>
    request<{ file_sha256: string; status: string }>(
      '/benchmark-review/cases/' + encodeURIComponent(caseId) + '/claims', body, 'PUT'),
  generateReviewWorksheets: () =>
    request<S['WorksheetGeneration']>('/benchmark-review/worksheets', {}),
  startBenchmarkReview: (body: S['BenchmarkAction']) =>
    request<S['BenchmarkRunStatus']>('/benchmark-review/run', body),
  benchmarkReviewRun: (key: string) =>
    request<S['BenchmarkRunStatus']>('/benchmark-review/runs/' + id(key, 32)),
  exportBenchmarkReviewJson: () =>
    request<{ dashboard: S['ReviewDashboard']; metrics: S['BenchmarkMetricsResponse'] }>(
      '/benchmark-review/export.json'),
  exportBenchmarkReviewCsv: () =>
    request<{ csv: string }>('/benchmark-review/export.csv'),
}
export const useCaps = () =>
  useQuery({ queryKey: ['caps'], queryFn: api.capabilities, refetchInterval: 30000 })
export const useSeeds = () => useQuery({ queryKey: ['seeds'], queryFn: api.seeds })
export const useJobs = () =>
  useQuery({
    queryKey: ['jobs'],
    queryFn: api.jobs,
    refetchInterval: (q) => (q.state.data?.some((j) => !terminal(j.status)) ? 1500 : false),
  })
export const useReports = () => useQuery({ queryKey: ['reports'], queryFn: api.reports })
export const useReport = (key: string) =>
  useQuery({
    queryKey: ['report', key],
    queryFn: () => api.report(key),
    enabled: !!key,
    staleTime: Infinity,
  })
