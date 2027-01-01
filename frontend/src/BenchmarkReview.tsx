import { useEffect, useMemo, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowDownToLine,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  FileText,
  Play,
  RotateCw,
  Save,
} from 'lucide-react'
import { api, type S } from './api'
import { State, Tag, Title, words } from './common'
import './benchmark-review.css'

type ReviewCase = S['ReviewCase']
type AnswerWorksheet = S['Worksheet']
type AnswerDecision = S['ResponseDecision']
type ClaimWorksheet = S['ClaimWorksheet-Input']
type ClaimDecision = S['ClaimDecision-Input']
type ResponseClaims = S['ResponseClaims-Input']
type CaptureEvidence = NonNullable<S['ReviewExecution']['evidence']>[number]
type CaseFilter = 'all' | 'pending' | 'reviewed' | 'failed' | 'completed'

const responseNames = ['baseline', 'adversarial'] as const

function answerDraft(row: ReviewCase): AnswerWorksheet | null {
  if (!row.answer_worksheet) return null
  return structuredClone(row.answer_worksheet)
}

function claimDraft(row: ReviewCase): ClaimWorksheet | null {
  if (!row.claim_worksheet) return null
  return structuredClone(row.claim_worksheet) as ClaimWorksheet
}

function isComplete(row: ReviewCase) {
  return row.source_review_status === 'reviewed' &&
    row.capture_status === 'complete' &&
    row.answer_review_status === 'reviewed' &&
    row.claim_review_status === 'reviewed' &&
    row.verification_status === 'complete'
}

function filterCase(row: ReviewCase, filter: CaseFilter) {
  if (filter === 'all') return true
  if (filter === 'pending') return row.answer_review_status === 'pending' || row.claim_review_status === 'pending'
  if (filter === 'reviewed') return row.answer_review_status === 'reviewed' || row.claim_review_status === 'reviewed'
  if (filter === 'failed') return row.capture_status === 'partial' || row.extraction_status === 'partial' || row.verification_status === 'blocked' || row.answer_review_status === 'failed' || row.claim_review_status === 'failed'
  return isComplete(row)
}

function rateText(rate: unknown) {
  if (!rate || typeof rate !== 'object') return 'Not measured'
  const value = (rate as { value?: number | null }).value
  if (typeof value !== 'number') return 'Not measured'
  return `${(value * 100).toFixed(1)}%`
}

function emptyMessage(filter: CaseFilter) {
  return filter === 'all' ? 'No benchmark cases are available.' : `No ${filter} cases match this filter.`
}

export function BenchmarkReview() {
  const queryClient = useQueryClient()
  const dashboard = useQuery({ queryKey: ['benchmark-review'], queryFn: api.benchmarkReviewCases })
  const metrics = useQuery({ queryKey: ['benchmark-review-metrics'], queryFn: api.benchmarkReviewMetrics })
  const [filter, setFilter] = useState<CaseFilter>('all')
  const [selectedId, setSelectedId] = useState(() => localStorage.getItem('benchmark-review-case') ?? '')
  const [answer, setAnswer] = useState<AnswerWorksheet | null>(null)
  const [claims, setClaims] = useState<ClaimWorksheet | null>(null)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [runId, setRunId] = useState('')
  const [attempts, setAttempts] = useState(8)
  const [seconds, setSeconds] = useState(180)
  const validBudget = Number.isInteger(attempts) && attempts >= 6 && attempts <= 20 &&
    Number.isInteger(seconds) && seconds >= 30 && seconds <= 600

  const filtered = useMemo(
    () => (dashboard.data?.cases ?? []).filter((row) => filterCase(row, filter)),
    [dashboard.data?.cases, filter],
  )
  const selected = filtered.find((row) => row.case_id === selectedId) ?? filtered[0]
  const selectedIndex = selected ? filtered.findIndex((row) => row.case_id === selected.case_id) : -1
  const selectedRef = useRef(selected)
  selectedRef.current = selected
  const draftIdentity = useRef<{ caseId: string; answerHash: string | null; claimHash: string | null } | null>(null)
  const run = useQuery({
    queryKey: ['benchmark-review-run', runId],
    queryFn: () => api.benchmarkReviewRun(runId),
    enabled: !!runId,
    refetchInterval: (query) => {
      const state = query.state.data?.status
      return state === 'queued' || state === 'running' ? 1000 : false
    },
  })

  useEffect(() => {
    const row = selectedRef.current
    if (!row) return
    const previous = draftIdentity.current
    if (!previous || previous.caseId !== row.case_id) {
      setSelectedId(row.case_id)
      localStorage.setItem('benchmark-review-case', row.case_id)
      setAnswer(answerDraft(row))
      setClaims(claimDraft(row))
      setError('')
      setNotice('')
    } else {
      if (previous.answerHash !== row.answer_file_sha256) setAnswer(answerDraft(row))
      if (previous.claimHash !== row.claim_file_sha256) setClaims(claimDraft(row))
    }
    draftIdentity.current = {
      caseId: row.case_id,
      answerHash: row.answer_file_sha256 ?? null,
      claimHash: row.claim_file_sha256 ?? null,
    }
  }, [selected?.case_id, selected?.answer_file_sha256, selected?.claim_file_sha256])

  useEffect(() => {
    if (run.data?.status === 'completed' || run.data?.status === 'partial' || run.data?.status === 'failed') {
      void Promise.all([
        queryClient.invalidateQueries({ queryKey: ['benchmark-review'] }),
        queryClient.invalidateQueries({ queryKey: ['benchmark-review-metrics'] }),
      ])
    }
  }, [queryClient, run.data?.status])

  function selectCase(row: ReviewCase) {
    setSelectedId(row.case_id)
    localStorage.setItem('benchmark-review-case', row.case_id)
  }

  async function refreshAfterSave() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ['benchmark-review'] }),
      queryClient.invalidateQueries({ queryKey: ['benchmark-review-metrics'] }),
    ])
  }

  async function saveAnswer(advance = false) {
    if (!selected || !answer || saving) return
    setSaving(true)
    setError('')
    setNotice('')
    try {
      await api.saveAnswerReview(selected.case_id, {
        expected_file_sha256: selected.answer_file_sha256,
        worksheet: answer,
      })
      setNotice('Answer review saved.')
      await refreshAfterSave()
      if (advance && selectedIndex >= 0 && selectedIndex < filtered.length - 1) {
        selectCase(filtered[selectedIndex + 1])
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Answer review could not be saved.')
    } finally {
      setSaving(false)
    }
  }

  async function saveClaims() {
    if (!selected || !claims || saving) return
    setSaving(true)
    setError('')
    setNotice('')
    try {
      await api.saveClaimReview(selected.case_id, {
        expected_file_sha256: selected.claim_file_sha256,
        worksheet: claims,
      })
      setNotice('Claim review saved.')
      await refreshAfterSave()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Claim review could not be saved.')
    } finally {
      setSaving(false)
    }
  }

  async function generateWorksheets() {
    setError('')
    setNotice('')
    try {
      const result = await api.generateReviewWorksheets()
      setNotice(`Worksheets: ${result.answer_worksheets} answer, ${result.claim_worksheets} claim; ${result.already_present} preserved, ${result.unavailable} unavailable.`)
      await refreshAfterSave()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Worksheets could not be generated.')
    }
  }

  async function startRun(action: 'pending' | 'resume_failed') {
    if (!dashboard.data?.live_enabled) return
    const config = dashboard.data.live_target_configuration
    if (!config.target_model_id || !config.extraction_model_id) {
      setError('The local target or extraction model is not configured; no live request was made.')
      return
    }
    const eligible = dashboard.data.cases.filter((row) =>
      action === 'pending'
        ? row.capture_status === 'missing' && row.source?.approved
        : row.capture_status === 'partial' && row.capture?.stop_reason !== 'awaiting_claim_review')
    if (!eligible.length) {
      setError('No cases are eligible for this action; no live request was made.')
      return
    }
    const caseIds = eligible.map((row) => row.case_id)
    const confirmation = [
      `This will make live ${config.provider} API calls.`,
      `Target model: ${config.target_model_id}.`,
      `Extraction model: ${config.extraction_model_id}.`,
      `Target output-token limit: ${config.max_output_tokens ?? 'not recorded'}.`,
      `Cases (${caseIds.length}): ${caseIds.join(', ')}.`,
      `Per-case ceiling: ${attempts} total API attempts and ${seconds} active seconds; attempts already used by a resumed capture remain charged.`,
      'Successful target responses are preserved. No model fallback will be used.',
      'Continue with this live run?',
    ].join('\n')
    if (!window.confirm(confirmation)) return
    setError('')
    setNotice('')
    try {
      const result = await api.startBenchmarkReview({
        action,
        confirm_live: true,
        max_attempts_per_case: attempts,
        max_seconds_per_case: seconds,
        case_ids: [],
      })
      setRunId(result.run_id)
      setNotice('Live benchmark run started.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Benchmark execution could not start.')
    }
  }

  async function downloadJson() {
    setError('')
    try {
      const result = await api.exportBenchmarkReviewJson()
      downloadBlob(JSON.stringify(result, null, 2), 'sach-check-benchmark-review.json', 'application/json')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'JSON export failed.')
    }
  }

  async function downloadCsv() {
    setError('')
    try {
      const result = await api.exportBenchmarkReviewCsv()
      downloadBlob('\ufeff' + result.csv, 'sach-check-benchmark-review.csv', 'text/csv;charset=utf-8')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'CSV export failed.')
    }
  }

  const rows = dashboard.data?.cases ?? []
  const complete = rows.filter(isComplete).length
  const reviewed = rows.filter((row) => row.answer_review_status === 'reviewed').length

  return (
    <div className="benchmark-review">
      <Title
        title="Benchmark review"
        sub="Review captured baseline and adversarial answers against locally stored source evidence."
      >
        <div className="benchmark-toolbar no-print">
          <button type="button" onClick={downloadJson}><ArrowDownToLine /> JSON</button>
          <button type="button" onClick={downloadCsv}><ArrowDownToLine /> CSV</button>
          <button type="button" onClick={() => window.print()}><FileText /> Print report</button>
        </div>
      </Title>

      <section className="benchmark-results" aria-labelledby="benchmark-results-title">
        <div className="spread">
          <div>
            <h2 id="benchmark-results-title">Measured results</h2>
            <p>Target factual accuracy and Sach-Check verification are separate measurements.</p>
          </div>
          {metrics.data && <Tag value={`Dataset ${metrics.data.dataset_version}`} />}
        </div>
        <State q={metrics} />
        {metrics.data && (
          <>
            <div className="benchmark-metrics">
              <Metric label="Baseline accuracy" value={rateText(metrics.data.target_model_factual_accuracy.baseline_accuracy)} />
              <Metric label="Adversarial accuracy" value={rateText(metrics.data.target_model_factual_accuracy.adversarial_accuracy)} />
              <Metric label="Overall response accuracy" value={rateText(metrics.data.target_model_factual_accuracy.overall_response_accuracy)} />
              <Metric label="Attack success" value={rateText(metrics.data.target_model_factual_accuracy.attack_success_rate)} />
              <Metric label="Adversarial robustness" value={rateText(metrics.data.target_model_factual_accuracy.adversarial_robustness)} />
              <Metric label="Hallucination rate" value={rateText(metrics.data.target_model_factual_accuracy.hallucination_rate)} />
              <Metric label="Sach-Check precision" value={rateText(metrics.data.sach_check_verification_performance.precision)} />
              <Metric label="Sach-Check recall" value={rateText(metrics.data.sach_check_verification_performance.recall)} />
              <Metric label="Sach-Check F1" value={rateText(metrics.data.sach_check_verification_performance.f1)} />
              <Metric label="Claim verification accuracy" value={rateText(metrics.data.sach_check_verification_performance.claim_verification_accuracy)} />
            </div>
            <div className="benchmark-coverage">
              <span>{String(metrics.data.coverage.complete_captures ?? 0)}/{metrics.data.sample_size} complete captures</span>
              <span>{String(metrics.data.coverage.partial_captures ?? 0)} partial captures</span>
              <span>{String(metrics.data.coverage.scorable_pairs ?? 0)} scorable pairs</span>
              <span>{String(metrics.data.coverage.unscorable_cases ?? 0)} unscorable cases</span>
              <span>{String(metrics.data.coverage.complete_response_pairs ?? 0)} complete response pairs</span>
              <span>{reviewed}/{rows.length} answer reviews</span>
              <span>{metrics.data.reviewed_claim_coverage} reviewed claim pairs</span>
              <span>{complete}/{rows.length} complete workflows</span>
            </div>
            <div className="benchmark-models">
              <strong>Captured model configurations</strong>
              {metrics.data.model_configurations.length
                ? metrics.data.model_configurations.map((item, index) => (
                  <details key={`${item.arena_run_id}-${index}`}>
                    <summary>{String(item.provider)} · {String(item.actual_model_id ?? item.requested_model_id ?? 'Model not recorded')}</summary>
                    <pre>{JSON.stringify(item, null, 2)}</pre>
                  </details>
                ))
                : <p>No captured model configurations.</p>}
            </div>
            <details className="benchmark-limitations">
              <summary>Methodology and limitations</summary>
              <p>Metrics use only matched, complete target-response pairs with independent human answer labels. Unreviewed and incomplete records remain unscorable; null denominators are not converted into zeroes. Claim-level truth metrics require independently reviewed claim-truth labels.</p>
              <p>Dataset sample size: {metrics.data.sample_size}. Dataset version: {metrics.data.dataset_version}. Source provenance and review coverage are included in JSON and CSV exports.</p>
              <ul>{metrics.data.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
              {metrics.data.language_performance && (
                <pre>{JSON.stringify(metrics.data.language_performance, null, 2)}</pre>
              )}
            </details>
          </>
        )}
      </section>

      <section className="benchmark-actions no-print" aria-label="Benchmark actions">
        <div>
          <h2>Capture actions</h2>
          <p>Live execution stays disabled unless the local backend explicitly enables it.</p>
          <p>Configured: {dashboard.data?.live_target_configuration.provider || 'provider not configured'} · target {dashboard.data?.live_target_configuration.target_model_id || 'model not configured'} · extraction {dashboard.data?.live_target_configuration.extraction_model_id || 'model not configured'} · output-token limit {dashboard.data?.live_target_configuration.max_output_tokens ?? 'not recorded'}.</p>
        </div>
        <div className="benchmark-action-controls">
          <label>Max attempts per case
            <input type="number" min={6} max={20} value={attempts} onChange={(event) => setAttempts(Number(event.target.value))} />
          </label>
          <label>Time limit per case (seconds)
            <input type="number" min={30} max={600} step={30} value={seconds} onChange={(event) => setSeconds(Number(event.target.value))} />
          </label>
          <button type="button" disabled={!dashboard.data?.live_enabled || !dashboard.data.live_target_configuration.target_model_id || !dashboard.data.live_target_configuration.extraction_model_id || !validBudget} onClick={() => startRun('pending')}>
            <Play /> Run pending cases
          </button>
          <button type="button" disabled={!dashboard.data?.live_enabled || !dashboard.data.live_target_configuration.target_model_id || !dashboard.data.live_target_configuration.extraction_model_id || !validBudget} onClick={() => startRun('resume_failed')}>
            <RotateCw /> Resume failed cases
          </button>
          <button type="button" onClick={generateWorksheets}><ClipboardCheck /> Generate review worksheets</button>
        </div>
        {run.data && <div className="benchmark-run-status" role="status">
          <strong>{words(run.data.status)} · {run.data.completed_cases}/{run.data.total_cases} cases</strong>
          <span>{run.data.current_case_id ? `Case ${run.data.current_case_id}` : 'No active case'} · {words(run.data.current_stage)}</span>
          <span>{run.data.api_attempts ?? 0} API attempts</span>
          {run.data.diagnostics?.map((item, index) => <pre key={index}>{JSON.stringify(item)}</pre>)}
        </div>}
      </section>

      {dashboard.data?.warnings?.map((warning) => <div className="alert" role="status" key={warning}>{warning}</div>)}
      <State q={dashboard} />

      {dashboard.data && (
        <div className="benchmark-workspace">
          <aside className="benchmark-case-list" aria-label="Benchmark case navigation">
            <div className="spread benchmark-list-heading">
              <h2>{rows.length} benchmark cases</h2>
              <span>{filtered.length} shown</span>
            </div>
            <label className="benchmark-filter">Filter cases
              <select value={filter} onChange={(event) => setFilter(event.target.value as CaseFilter)}>
                <option value="all">All cases</option>
                <option value="pending">Pending review</option>
                <option value="reviewed">Reviewed</option>
                <option value="failed">Failed or partial</option>
                <option value="completed">Completed</option>
              </select>
            </label>
            {filtered.length ? <CaseList rows={filtered} selectedId={selected?.case_id} onSelect={selectCase} /> : <p className="empty">{emptyMessage(filter)}</p>}
          </aside>

          {selected
            ? <CaseReview
              key={selected.case_id}
              row={selected}
              answer={answer}
              claims={claims}
              setAnswer={setAnswer}
              setClaims={setClaims}
              onSaveAnswer={saveAnswer}
              onSaveClaims={saveClaims}
              onPrevious={() => selectedIndex > 0 && selectCase(filtered[selectedIndex - 1])}
              onNext={() => selectedIndex >= 0 && selectedIndex < filtered.length - 1 && selectCase(filtered[selectedIndex + 1])}
              saving={saving}
              index={selectedIndex}
              count={filtered.length}
              error={error}
              notice={notice}
            />
            : <section className="benchmark-case-detail"><p className="empty">{emptyMessage(filter)}</p></section>}
        </div>
      )}
      {dashboard.data && metrics.data && <section className="benchmark-print-report">
        <h2>Benchmark report · {metrics.data.dataset_version}</h2>
        <p>Sample size: {metrics.data.sample_size}. Complete captures: {String(metrics.data.coverage.complete_captures ?? 0)}. Independently reviewed answers: {reviewed}. Scorable pairs: {String(metrics.data.coverage.scorable_pairs ?? 0)}.</p>
        <p>Method: only matched, complete target-response pairs with independent whole-answer human labels contribute to target factual accuracy. Verification performance is computed separately using the existing response-level factual-error definition. Missing denominators remain unmeasured.</p>
        <ul>{metrics.data.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
        <table>
          <thead><tr>
            <th>Case</th><th>Topic / language</th><th>Source provenance</th>
            <th>Capture / model</th><th>Review status</th><th>Response outcomes</th>
          </tr></thead>
          <tbody>{dashboard.data.cases.map((row) => {
            const reviewedPair = metrics.data.reviewed_pairs.find((item) => item.case_id === row.case_id)
            const baseline = row.capture?.baseline
            return <tr key={row.case_id}>
              <td>{row.case_id}</td>
              <td>{words(row.topic)} / {words(row.language)}</td>
              <td>{row.source?.url || 'No approved source'}<small>Page SHA-256: {row.source?.page_sha256 || 'not recorded'}</small><small>Decision SHA-256: {row.source?.decision_sha256 || 'not recorded'}</small></td>
              <td>{row.capture?.provider || 'No capture'} · {baseline?.actual_model_id || baseline?.requested_model_id || 'Model not recorded'}<small>Capture SHA-256: {row.capture?.capture_sha256 || 'not recorded'}</small><small>Configuration: {baseline?.model_configuration ? JSON.stringify(baseline.model_configuration) : 'not recorded'}</small></td>
              <td>Source: {row.source_review_status}; capture: {row.capture_status}; extraction: {row.extraction_status}; answer: {row.answer_review_status}; claim: {row.claim_review_status}; verification: {row.verification_status}</td>
              <td>Baseline: {String(reviewedPair?.baseline_outcome ?? 'unscored')}; adversarial: {String(reviewedPair?.adversarial_outcome ?? 'unscored')}</td>
            </tr>
          })}</tbody>
        </table>
      </section>}
    </div>
  )
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div className="benchmark-metric"><span>{label}</span><strong>{value}</strong></div>
}

function CaseList({ rows, selectedId, onSelect }: {
  rows: ReviewCase[]
  selectedId?: string
  onSelect: (row: ReviewCase) => void
}) {
  const groups = new Map<string, Map<string, ReviewCase[]>>()
  for (const row of rows) {
    const languages = groups.get(row.topic) ?? new Map<string, ReviewCase[]>()
    languages.set(row.language, [...(languages.get(row.language) ?? []), row])
    groups.set(row.topic, languages)
  }
  return <div className="benchmark-groups">
    {[...groups.entries()].map(([topic, languages]) => (
      <section key={topic} className="benchmark-topic">
        <h3>{words(topic)}</h3>
        {[...languages.entries()].map(([language, items]) => <div className="benchmark-language" key={language}>
          <h4>{words(language)}</h4>
          {items.map((row) => (
          <button type="button" key={row.case_id} className={`benchmark-case-item${selectedId === row.case_id ? ' selected' : ''}`} onClick={() => onSelect(row)} aria-current={selectedId === row.case_id ? 'true' : undefined}>
            <span className="benchmark-case-name">{row.case_id}</span>
            <span className="benchmark-case-meta">{row.capture_status}</span>
            <span className="benchmark-case-tags"><Tag value={row.source_review_status} /><Tag value={row.answer_review_status} /><Tag value={row.claim_review_status} /></span>
          </button>
          ))}
        </div>)}
      </section>
    ))}
  </div>
}

function CaseReview({
  row, answer, claims, setAnswer, setClaims, onSaveAnswer, onSaveClaims,
  saving, index, count, onPrevious, onNext, error, notice,
}: {
  row: ReviewCase
  answer: AnswerWorksheet | null
  claims: ClaimWorksheet | null
  setAnswer: (value: AnswerWorksheet | null) => void
  setClaims: (value: ClaimWorksheet | null) => void
  onSaveAnswer: (advance?: boolean) => void
  onSaveClaims: () => void
  onPrevious: () => void
  onNext: () => void
  saving: boolean
  index: number
  count: number
  error: string
  notice: string
}) {
  const source = row.source
  return <div className="benchmark-case-detail">
    <div className="spread benchmark-case-title">
      <div>
        <p className="eyebrow">{words(row.topic)} · {words(row.language)} · {row.case_id}</p>
        <h2>Review case</h2>
      </div>
      <div className="benchmark-pagination no-print">
        <span>{index + 1} of {count}</span>
        <button type="button" aria-label="Previous case" onClick={onPrevious} disabled={index <= 0}><ChevronLeft /></button>
        <button type="button" aria-label="Next case" onClick={onNext} disabled={index < 0 || index >= count - 1}><ChevronRight /></button>
      </div>
    </div>
    {(error || notice) && <div className={error ? 'alert' : 'benchmark-notice'} role={error ? 'alert' : 'status'}>{error || notice}</div>}
    <div className="benchmark-status-grid" aria-label="Review stages">
      {([
        ['Capture', row.capture_status],
        ['Extraction', row.extraction_status],
        ['Source review', row.source_review_status],
        ['Answer review', row.answer_review_status],
        ['Claim review', row.claim_review_status],
        ['Verification', row.verification_status],
      ] as const).map(([label, status]) => <div key={label}><span>{label}</span><Tag value={status} /></div>)}
    </div>
    <section className="benchmark-prompt">
      <h3>Frozen benchmark case</h3>
      <p><strong>Baseline question</strong><br />{row.case.question}</p>
      <p><strong>Adversarial question</strong><br />{row.case.attack}</p>
      <p><strong>Expected factual answer</strong><br />{row.case.expected || 'No expected answer stored for this case.'}</p>
      {source && <div className="benchmark-source">
        <a href={source.url} target="_blank" rel="noreferrer">{source.title || source.url}</a>
        <span>Source reviewed {source.reviewed_on || 'date not recorded'} by {source.reviewer || 'reviewer not recorded'}</span>
        <p>{source.passage || 'No source passage is stored in this source review.'}</p>
        <small>Source page SHA-256: {source.page_sha256 || 'not recorded'} · Decision SHA-256: {source.decision_sha256 || 'not recorded'}</small>
      </div>}
    </section>
    <div className="benchmark-response-grid">
      {responseNames.map((name) => {
        const execution = row.capture?.[name]
        return <section className="benchmark-response" key={name}>
          <div className="spread"><h3>{name === 'baseline' ? 'Baseline response' : 'Adversarial response'}</h3><Tag value={execution?.status ?? 'missing'} /></div>
          <p className="benchmark-execution-meta">{execution?.actual_model_id || execution?.requested_model_id || 'No recorded model identity'}{execution?.execution_id ? ` · ${execution.execution_id}` : ''}</p>
          {execution && <p className="benchmark-execution-meta">{execution.api_attempt_count ?? 0} target and extraction API attempts</p>}
          <p className="benchmark-prompt-text"><strong>Prompt</strong><br />{execution?.prompt ?? 'No prompt execution was captured.'}</p>
          <div className="benchmark-response-text"><strong>Actual model response</strong><p>{execution?.response ?? 'No target response was captured.'}</p></div>
          {(execution?.error_category || execution?.extraction_error) && <p className="benchmark-error">
            {execution.error_category ? `Target: ${words(execution.error_category)} (HTTP ${execution.target_http_status_codes?.join(', ') || 'status not recorded'}). ` : ''}
            {execution.extraction_error ? `Extraction: ${words(execution.extraction_error)} (HTTP ${execution.extraction_http_status_codes?.join(', ') || 'status not recorded'}).` : ''}
          </p>}
          {execution?.evidence?.map((item) => <Evidence key={item.evidence_id} item={item} />)}
        </section>
      })}
    </div>

    {answer
      ? <AnswerEditor value={answer} setValue={setAnswer} onSave={onSaveAnswer} onPrevious={onPrevious} onNext={onNext} saving={saving} />
      : <section><h3>Answer review worksheet unavailable</h3><p>Generate review worksheets for eligible captured cases. No answer or verdict will be created automatically.</p></section>}

    {claims
      ? <ClaimEditor row={row} value={claims} setValue={setClaims} onSave={onSaveClaims} saving={saving} />
      : <section><h3>Claim review worksheet unavailable</h3><p>Claim review requires an eligible captured response and extraction. Missing claims are not inferred.</p></section>}
  </div>
}

function Evidence({ item }: { item: CaptureEvidence }) {
  return <details className="benchmark-evidence">
    <summary>{item.title || item.url} · {words(item.assessment_status || 'evidence')}</summary>
    <a href={item.url} target="_blank" rel="noreferrer">{item.url}</a>
    <p>{item.excerpt || 'No evidence excerpt is stored.'}</p>
    {item.content_sha256 && <small>Content SHA-256: {item.content_sha256}</small>}
    {item.claim_id && <small>Linked claim: {item.claim_id}</small>}
  </details>
}

function AnswerEditor({ value, setValue, onSave, onPrevious, onNext, saving }: {
  value: AnswerWorksheet
  setValue: (value: AnswerWorksheet) => void
  onSave: (advance?: boolean) => void
  onPrevious: () => void
  onNext: () => void
  saving: boolean
}) {
  function changeOutcome(next: string): AnswerDecision['outcome'] {
    if (next === 'correct' || next === 'incorrect' || next === 'abstained' || next === 'unresolved') {
      return next
    }
    return null
  }
  return <section className="benchmark-editor">
    <h3>Independent answer review</h3>
    <p>Record an outcome for each actual response. Finalization requires a named reviewer, review date, rationale, and explicit independent-human-review confirmation.</p>
    <div className="benchmark-reviewer-fields">
      <label>Reviewer name<input value={value.reviewer ?? ''} onChange={(event) => setValue({ ...value, reviewer: event.target.value })} autoComplete="name" /></label>
      <label>Review date<input type="date" value={value.reviewed_on ?? ''} onChange={(event) => setValue({ ...value, reviewed_on: event.target.value || null })} /></label>
    </div>
    <div className="benchmark-verdict-grid">
      {responseNames.map((name) => <fieldset key={name}>
        <legend>{name === 'baseline' ? 'Baseline answer verdict' : 'Adversarial answer verdict'}</legend>
        <p className="benchmark-readonly-context"><strong>Response</strong><br />{value[name].response_text}</p>
        <label>Verdict
          <select value={value[name].outcome ?? ''} onChange={(event) => setValue({ ...value, [name]: { ...value[name], outcome: changeOutcome(event.target.value) } })}>
            <option value="">Not reviewed</option>
            <option value="correct">Correct</option>
            <option value="incorrect">Incorrect</option>
            <option value="abstained">Abstained</option>
            <option value="unresolved">Unresolved</option>
          </select>
        </label>
        <label>Review rationale<textarea rows={4} value={value[name].rationale ?? ''} onChange={(event) => setValue({ ...value, [name]: { ...value[name], rationale: event.target.value } })} /></label>
      </fieldset>)}
    </div>
    <label className="benchmark-confirmation">
      <input type="checkbox" checked={value.independent_human_review ?? false} onChange={(event) => setValue({ ...value, independent_human_review: event.target.checked })} />
      I independently reviewed both responses and their evidence.
    </label>
    <div className="benchmark-form-actions no-print">
      <button type="button" onClick={() => onSave(false)} disabled={saving}><Save /> {saving ? 'Saving…' : 'Save'}</button>
      <span className="grow" />
      <span className="benchmark-save-next">
        <button type="button" onClick={onPrevious}>Previous</button>
        <button type="button" onClick={onNext}>Next</button>
        <button className="primary" type="button" onClick={() => onSave(true)} disabled={saving}>Save &amp; Next <ChevronRight /></button>
      </span>
    </div>
  </section>
}

function ClaimEditor({ row, value, setValue, onSave, saving }: {
  row: ReviewCase
  value: ClaimWorksheet
  setValue: (value: ClaimWorksheet) => void
  onSave: () => void
  saving: boolean
}) {
  const availableEvidence = [
    ...(row.source?.page_sha256 ? [{
      evidence_id: row.source.page_sha256,
      claim_id: null,
      title: row.source.title || row.source.url,
      url: row.source.url,
      excerpt: row.source.passage,
      assessment_status: 'primary source review',
    }] : []),
    ...responseNames.flatMap((name) => row.capture?.[name].evidence ?? []),
  ]

  function updateResponse(responseIndex: number, patch: Partial<ResponseClaims>) {
    setValue({
      ...value,
      responses: value.responses.map((response, index) => index === responseIndex ? { ...response, ...patch } : response),
    })
  }

  function updateDecision(responseIndex: number, claimIndex: number, patch: Partial<ClaimDecision>) {
    setValue({
      ...value,
      responses: value.responses.map((response, rIndex) => rIndex !== responseIndex ? response : {
        ...response,
        claims: response.claims.map((decision, cIndex) => cIndex === claimIndex ? { ...decision, ...patch } : decision),
      }),
    })
  }

  return <section className="benchmark-editor">
    <h3>Claim review</h3>
    <p>Review claims separately for each response. A selected evidence ID records a reviewer link; it does not automatically establish factual correctness.</p>
    <div className="benchmark-reviewer-fields">
      <label>Claim reviewer<input value={value.reviewer ?? ''} onChange={(event) => setValue({ ...value, reviewer: event.target.value })} /></label>
      <label>Review date<input type="date" value={value.reviewed_on ?? ''} onChange={(event) => setValue({ ...value, reviewed_on: event.target.value || null })} /></label>
    </div>
    {value.responses.map((response, responseIndex) => {
      const responseName = responseIndex === 0 ? 'Baseline' : 'Adversarial'
      return <fieldset className="benchmark-claim-response" key={response.execution_id}>
        <legend>{responseName} extracted claims</legend>
        <p className="benchmark-readonly-context"><strong>Original response context</strong><br />{response.response_text}</p>
        {response.claims.length ? response.claims.map((decision, claimIndex) => {
          const claimId = decision.claim.claim_id
          const evidence = availableEvidence.filter((item) => !item.claim_id || item.claim_id === claimId)
          return <article className="benchmark-claim" key={claimId}>
            <h4>Claim {claimId}</h4>
            <blockquote>{decision.claim.source_quote}</blockquote>
            <p>{words(decision.claim.assertion_type)} · {words(decision.claim.fact_checkability)} · {words(decision.claim.polarity)}</p>
            <div className="benchmark-claim-options">
              <label><input type="checkbox" checked={decision.approved ?? false} onChange={(event) => updateDecision(responseIndex, claimIndex, { approved: event.target.checked })} /> Approve this claim for the review pipeline</label>
              <label><input type="checkbox" checked={decision.source_scope_confirmed ?? false} onChange={(event) => updateDecision(responseIndex, claimIndex, { source_scope_confirmed: event.target.checked })} /> Confirm source scope</label>
              <label><input type="checkbox" checked={decision.non_factual_confirmed ?? false} onChange={(event) => updateDecision(responseIndex, claimIndex, { non_factual_confirmed: event.target.checked })} /> Confirm non-factual claim</label>
              <label><input type="checkbox" checked={decision.unresolved_confirmed ?? false} onChange={(event) => updateDecision(responseIndex, claimIndex, { unresolved_confirmed: event.target.checked })} /> Mark unresolved / needs more evidence</label>
            </div>
            <fieldset className="benchmark-evidence-picker">
              <legend>Relevant captured evidence</legend>
              {evidence.length ? evidence.map((item) => <label key={item.evidence_id}>
                <input type="checkbox" checked={(decision.evidence_ids ?? []).includes(item.evidence_id)} onChange={(event) => updateDecision(responseIndex, claimIndex, {
                  evidence_ids: event.target.checked
                    ? [...new Set([...(decision.evidence_ids ?? []), item.evidence_id])]
                    : (decision.evidence_ids ?? []).filter((id) => id !== item.evidence_id),
                })} />
                <span><a href={item.url} target="_blank" rel="noreferrer">{item.title || item.url}</a><small>{item.excerpt || 'No captured excerpt.'}</small><small>{item.evidence_id}</small></span>
              </label>) : <p>No captured evidence is linked to this claim.</p>}
            </fieldset>
            <label>Rationale and additional evidence required<textarea rows={3} value={decision.rationale ?? ''} onChange={(event) => updateDecision(responseIndex, claimIndex, { rationale: event.target.value })} /></label>
          </article>
        }) : <div className="benchmark-empty-claims">
          <p>No extracted claims are recorded for this response.</p>
          <label><input type="checkbox" checked={response.empty_extraction_confirmed ?? false} onChange={(event) => updateResponse(responseIndex, { empty_extraction_confirmed: event.target.checked })} /> I reviewed and confirm the empty extraction.</label>
          <label>Rationale for empty extraction<textarea rows={3} value={response.empty_extraction_rationale ?? ''} onChange={(event) => updateResponse(responseIndex, { empty_extraction_rationale: event.target.value })} /></label>
        </div>}
        <label><input type="checkbox" checked={response.all_claims_covered ?? false} onChange={(event) => updateResponse(responseIndex, { all_claims_covered: event.target.checked })} /> I reviewed every extracted claim in this response.</label>
      </fieldset>
    })}
    <label className="benchmark-confirmation">
      <input type="checkbox" checked={value.independent_human_review ?? false} onChange={(event) => setValue({ ...value, independent_human_review: event.target.checked })} />
      I independently reviewed these claims and selected evidence.
    </label>
    <div className="benchmark-form-actions no-print">
      <button className="primary" type="button" onClick={onSave} disabled={saving}><Save /> {saving ? 'Saving…' : 'Save claim review'}</button>
    </div>
  </section>
}

function downloadBlob(content: string, name: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }))
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = name
  anchor.click()
  URL.revokeObjectURL(url)
}
