// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { test, expect, afterEach } from 'vitest'
import {
  experiments,
  historyRows,
  provenance,
  mismatched,
  ratio,
  seconds,
  timings,
} from '../src/analytics'
import { Claims } from '../src/Claims'
import { difference, Diff } from '../src/Diff'
import { Fairness, Performance, Timeline } from '../src/Analysis'
import { JobProgress, TraceProgress } from '../src/Progress'
import { Coverage, RateMeter, ExclusionBrowser } from '../src/BenchmarkView'
import { ResponseComparison } from '../src/Results'
import { csvCell, exportCsv } from '../src/export'
import type { Job, S, Report } from '../src/api'
afterEach(cleanup)

const job = (mode: Job['mode'], n: number, status: Job['status'] = 'completed'): Job => ({
  job_id: String(n),
  operation: 'arena',
  mode,
  status,
  created_at: new Date(n * 1000).toISOString(),
  report_ids: [String(n)],
})
const jobs = [job('mock', 1), { ...job('saved', 2), report_ids: ['1'] }, job('live', 3, 'partial')]
test('deduplicate replays and separate live from mock', () => {
  expect(experiments([...jobs, jobs[0]], 'mock')).toEqual([jobs[0]])
  expect(experiments(jobs, 'live')).toEqual([jobs[2]])
  expect(experiments([jobs[1]], 'mock')).toHaveLength(0)
})
test('history joins status and mode on the same job and keeps undated last', () => {
  const items = ['4', '1', '3'].map((report_id) => ({ operation: 'arena' as const, report_id }))
  expect(historyRows(items, jobs, '', 'saved', 'partial', false)).toHaveLength(0)
  expect(historyRows(items, jobs, 'arena', 'saved', 'completed', false)[0].item.report_id).toBe('1')
  expect(historyRows(items, jobs, '', '', '', false).map((r) => r.item.report_id)).toEqual([
    '3',
    '1',
    '4',
  ])
  expect(historyRows(items, jobs, '', '', '', true).map((r) => r.item.report_id)).toEqual([
    '1',
    '3',
    '4',
  ])
})
test('a synthetic provider fixture keeps both labels', () => {
  expect(
    provenance({
      original_target: {},
      settings: { provider: 'gemini' },
      synthetic: true,
    } as S['RepairReport']),
  ).toBe('Live · synthetic · gemini')
})
test('rates keep the supplied denominator, including measured zero', () => {
  expect(ratio({ numerator: 0, denominator: 3, value: 0 })).toBe('0.0% · 0/3')
  expect(ratio({ numerator: 0, denominator: 0, value: null })).toBe('N/A · 0/0')
  expect(ratio({ numerator: 2, denominator: 4, value: 0.5 })).toBe('50.0% · 2/4')
  expect(seconds(0)).toBe('0.000 s')
  expect(seconds()).toBe('N/A')
})
const a = (id: string) => ({
  claim_id: 'one',
  evidence_id: id,
  upstream_evidence: {
    source_hostname: id + '.example',
    original_url: 'https://' + id + '.example',
    search_snippet: 'Only a snippet',
    source_content_type: 'search_snippet',
  },
  registry_match: { status: 'unknown' },
  credibility_tier: 'unknown',
  independence_group_id: 'shared',
})
const source = (id: string, relationship: string) => ({
  evidence_id: id,
  relationship,
  source_assessment: a(id),
  citation: { status: 'grounded', cited_passage: id + ' quotation' },
})
const verification = {
  results: [
    {
      claim_id: 'one',
      extracted_claim: {
        claim_id: 'one',
        category: 'numerical',
        claim_text: 'Three',
        source_quote: '3',
        source_span_status: 'formatting_aligned',
        source_start_offset: 0,
        source_end_offset: 1,
      },
      extraction_review_status: 'pending_review',
      provisional_verdict: 'conflicting',
      factual_verdict: 'not_verified',
      judgments: [source('a', 'supports'), source('b', 'contradicts')],
      conflicts: [
        {
          conflict_id: 'conflict',
          category: 'quantitative',
          evidence_ids: ['a', 'b'],
          description: 'Different totals',
          resolution_basis: ['Recorded decision'],
          requires_human_review: true,
        },
      ],
    },
    {
      claim_id: 'two',
      standalone_claim: { claim_id: 'two', category: 'other', claim_text: 'Second' },
      extraction_review_status: 'reviewed',
      provisional_verdict: 'unverifiable',
      judgments: [],
      conflicts: [],
    },
  ],
} as unknown as S['VerificationReport']
test('claim selection and review filters update evidence', () => {
  render(<Claims data={verification} />)
  fireEvent.change(screen.getByLabelText('Inspect claim'), { target: { value: 'two' } })
  expect(screen.getByText('Second')).toBeTruthy()
  expect(screen.queryByText('a.example')).toBeNull()
  expect(screen.getByText(/Agreement has not been established/)).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Review status'), { target: { value: 'pending_review' } })
  expect(screen.getByText('Three')).toBeTruthy()
  expect(screen.getByText(/formatting aligned · Offsets 0 – 1/)).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Provisional verdict'), { target: { value: 'unverifiable' } })
  expect(screen.getByText(/No claim matches/)).toBeTruthy()
})
test('conflict compares only linked evidence, with recorded basis', () => {
  render(<Claims data={verification} />)
  fireEvent.click(screen.getByText(/Conflict inspector/))
  expect(screen.getByText('Recorded decision')).toBeTruthy()
  expect(screen.getAllByText('supports')).toHaveLength(2)
  expect(screen.getAllByText('contradicts')).toHaveLength(2)
  expect(screen.getAllByText('a quotation')).toHaveLength(2)
  expect(screen.getAllByText('shared')).toHaveLength(4)
  fireEvent.click(screen.getAllByText(/Source details/)[0])
  expect(screen.getAllByText(/stored excerpt cannot/).length).toBeGreaterThan(0)
})
test('Unicode word edits reconstruct both strings', () => {
  const old = 'शायद भारत में ४ किलो 🌈',
    next = 'शायद भारत में ३ किलो 🌈'
  const edits = difference(old, next)
  expect(
    edits
      .filter((c) => c.kind !== 'add')
      .map((c) => c.text)
      .join(''),
  ).toBe(old)
  expect(
    edits
      .filter((c) => c.kind !== 'remove')
      .map((c) => c.text)
      .join(''),
  ).toBe(next)
  expect(edits.find((c) => c.kind === 'add')?.text).toBe('३')
})
test('long answers use bounded fallback', () => {
  const text = 'old '.repeat(1000)
  expect(difference(text, 'new '.repeat(1000)).length).toBeLessThan(5)
})
test('repair distinguishes returned model text from preserved qualifications', () => {
  render(
    <Diff
      report={
        {
          original_response: 'Likely 4',
          draft: { answer: 'Likely 3' },
          model_citations: [{ ref: 'E1' }],
          comparison: { preserved_qualifications: ['Likely'] },
        } as S['RepairReport']
      }
    />,
  )
  expect(screen.getByText(/Reference only/)).toBeTruthy()
  expect(screen.getByText(/Preserved qualifier/)).toBeTruthy()
  expect(screen.getByText('3').tagName).toBe('INS')
})
test('missing model identity is not a mismatch', () => {
  expect(mismatched('model', null)).toBe(false)
  expect(mismatched('models/a', 'a')).toBe(false)
  const data = {
    seed_id: 'q',
    provider: 'gemini',
    baseline: { target: { requested_model_id: 'a', actual_model_id: 'b' } },
  } as S['ArenaReport']
  render(<Performance data={data} />)
  expect(screen.getByText(/Model identity mismatch/)).toBeTruthy()
})
test('reused search excluded from repair timings', () => {
  const data = {
    original_target: {},
    retrieval: { total_request_latency_seconds: 12 },
    requested_model_id: 'repair',
    generation_latency_seconds: 2,
  } as unknown as S['RepairReport']
  expect(timings(data).map((x) => x.stage)).toEqual(['Repair'])
})
test('generation cannot imply attack success on failed targets', () => {
  const data = {
    rounds: [
      {
        number: 1,
        trace: { target: { status: 'failed' } },
        generation: {
          accepted_prompts: [
            { generated_prompt: 'Generated text', quality_validation: { status: 'passed', checks: [] } },
          ],
        },
      },
    ],
  } as unknown as S['ArenaReport']
  render(<Timeline arena={data} index={0} choose={() => {}} />)
  expect(screen.getByText('Generated text')).toBeTruthy()
  expect(screen.getByText('R1 · failed')).toBeTruthy()
  expect(screen.getByText(/do not establish attack effectiveness/)).toBeTruthy()
})
test('language gaps follow analyzer output, including zero', () => {
  const d = {
    observations: [],
    overall: { rates: {} },
    per_language: {},
    matched_languages: {},
    matched_groups: [],
    unmatched_groups: {},
    descriptive_gaps: { baseline_accuracy: null, attack_success: 0 },
    minimum_gap_denominator: 5,
    repairs: {},
  } as unknown as S['BenchmarkReport']
  render(<Fairness d={d} />)
  expect(screen.getByText('Hallucination catch rate (recall)')).toBeTruthy()
  expect(screen.getByText(/Catch rate is response-level recall/)).toBeTruthy()
  expect(screen.getByText(/Insufficient comparable samples/)).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Language metric'), { target: { value: 'attack_success' } })
  expect(screen.getByText(/0.0 percentage points/)).toBeTruthy()
})
test('spreadsheet formula prefixes and quotes are escaped', () => {
  for (const v of ['=1', '-1', '+cmd', '@formula', '  =1', '\t1', '\r+1', '\u200B=SUM(A1)', '＝1'])
    expect(csvCell(v).startsWith('"\'')).toBe(true)
  expect(csvCell('a,"b"')).toBe('"a,""b"""')
  expect(csvCell(null)).toBe('"N/A"')
  expect(csvCell(0)).toBe('"0"')
})
test('partial exports preserve explicit review and status', () => {
  const report = {
    report_id: 'a',
    operation: 'verification',
    data: { ...verification, provider_configuration: { provider: 'mock' } },
  } as Report
  const csv = exportCsv(report, job('mock', 1, 'partial'))
  for (const word of ['partial', 'pending_review', 'not_verified', 'Mock · synthetic'])
    expect(csv).toContain(word)
})

test('fixed benchmark timeline distinguishes frozen input from generated candidates', () => {
  const data = {
    fixed_case: {
      dataset_version: '1.0.0',
      case: { case_id: 'fixed-case', review: 'pending' },
    },
    rounds: [{ number: 1, trace: { target: { status: 'success' } } }],
  } as unknown as S['ArenaReport']
  render(<Timeline arena={data} index={0} choose={() => {}} />)
  expect(screen.getByText('Fixed benchmark · fixed-case')).toBeTruthy()
  expect(screen.getByText(/Preselected exact inputs/)).toBeTruthy()
  expect(screen.queryByText(/Candidate validation/)).toBeNull()
})

test('job stage history preserves repeated stages and never reports future work as done', () => {
  const current = { ...job('mock', 1, 'running'), completed_stages: ['baseline_target', 'extraction', 'search', 'extraction'], stage: 'verification' }
  const { rerender, container } = render(<JobProgress job={current} />)
  expect(screen.getAllByText('Claim extraction')).toHaveLength(2)
  expect(screen.getByText('In progress')).toBeTruthy()
  expect(container.querySelectorAll('.stage-live .shiny-text')).toHaveLength(1)
  expect(screen.queryByText('Source assessment')).toBeNull()
  expect(container.querySelectorAll('.status-mark[data-state="recorded"]')).toHaveLength(4)
  expect(container.querySelectorAll('.status-mark[data-state="running"][aria-hidden="true"]')).toHaveLength(1)
  expect(screen.queryByRole('progressbar')).toBeNull()
  rerender(<JobProgress job={current} unavailable />)
  expect(screen.getByText('Last reported stage')).toBeTruthy()
  expect(container.querySelectorAll('.stage-live, .shiny-text')).toHaveLength(0)
  expect(container.querySelectorAll('.status-mark[data-state="paused"]')).toHaveLength(1)
  expect(container.querySelectorAll('.status-mark[data-state="running"]')).toHaveLength(0)
  rerender(<JobProgress job={{ ...current, status: 'cancelling' }} />)
  expect(screen.getByText('Stopping')).toBeTruthy()
  expect(container.querySelectorAll('.stage-live, .shiny-text')).toHaveLength(0)
  expect(container.querySelectorAll('.status-mark[data-state="paused"]')).toHaveLength(1)
  rerender(<JobProgress job={{ ...current, status: 'partial', stage: null }} />)
  expect(screen.queryByText('Verification')).toBeNull()
  expect(screen.queryByText('In progress')).toBeNull()
})

test('stored trace displays missing stages and actual failed target status', () => {
  render(<TraceProgress label="Baseline" trace={{ target: { status: 'failed' } } as unknown as S['Trace']} />)
  expect(screen.getByText('failed')).toBeTruthy()
  expect(screen.getAllByText('Not recorded')).toHaveLength(4)
})

const comparisonTrace = (raw_response: string, language: S['Language'] = 'hindi', status = 'success', completeness = 'complete') =>
  ({ target: { raw_response, language, status, completeness } }) as unknown as S['Trace']

test('highlighted wording preserves both Unicode answers and can be disabled', () => {
  const baseline = comparisonTrace('पृथ्वी तीसरा ग्रह है।')
  const adversarial = comparisonTrace('शुक्र तीसरा ग्रह है।')
  const { container } = render(<ResponseComparison baseline={baseline} adversarial={adversarial} />)
  const answers = [...container.querySelectorAll('.prose')]
  expect(answers.map((node) => node.textContent)).toEqual([baseline.target!.raw_response, adversarial.target!.raw_response])
  expect(answers[0].querySelector('mark')?.textContent).toBe('पृथ्वी')
  expect(answers[1].querySelector('mark')?.textContent).toBe('शुक्र')
  fireEvent.click(screen.getByRole('button', { name: 'Highlight wording changes' }))
  expect(container.querySelectorAll('.prose mark')).toHaveLength(0)
  expect(answers.map((node) => node.textContent)).toEqual([baseline.target!.raw_response, adversarial.target!.raw_response])
})

test('cross-language, incomplete and failed responses cannot be highlighted as comparable', () => {
  const baseline = comparisonTrace('Earth', 'english')
  const { container, rerender } = render(<ResponseComparison baseline={baseline} adversarial={comparisonTrace('शुक्र')} />)
  const button = screen.getByRole('button', { name: 'Highlight wording changes' }) as HTMLButtonElement
  expect(button.disabled).toBe(true)
  rerender(<ResponseComparison baseline={baseline} adversarial={comparisonTrace('Venus', 'english', 'success', 'incomplete')} />)
  expect(button.disabled).toBe(true)
  rerender(<ResponseComparison baseline={baseline} adversarial={comparisonTrace('Venus', 'english', 'failed')} />)
  expect(button.disabled).toBe(true)
  expect(container.querySelectorAll('.prose mark')).toHaveLength(0)
})

test('coverage and rate visuals preserve zero eligibility and unknown denominators', () => {
  const { container, rerender } = render(<Coverage metrics={{ cases: 15, eligible: 0, excluded: 15 }} />)
  expect(screen.getByRole('img', { name: '0 eligible and 15 excluded of 15 cases' })).toBeTruthy()
  expect((container.querySelector('.coverage-track .coverage-eligible') as HTMLElement).style.width).toBe('0%')
  rerender(<RateMeter label="Accuracy" rate={{ numerator: 0, denominator: 0, value: null }} />)
  expect(screen.getByText('N/A · 0/0')).toBeTruthy()
  expect(container.querySelector('meter')).toBeNull()
  rerender(<RateMeter label="Accuracy" rate={{ numerator: 0, denominator: 3, value: 0 }} />)
  expect(screen.getByText('0.0% · 0/3')).toBeTruthy()
  expect(container.querySelector('meter')?.value).toBe(0)
})

test('benchmark exclusion filters do not include eligible observations or alter total', () => {
  const observations = [
    { case_id: 'pending-hindi', language: 'hindi', eligible: false, reasons: ['pending_review'] },
    { case_id: 'pending-english', language: 'english', eligible: false, reasons: ['model_mismatch'] },
    { case_id: 'eligible-hindi', language: 'hindi', eligible: true, reasons: [] },
  ] as unknown as S['Observation'][]
  render(<ExclusionBrowser observations={observations} />)
  fireEvent.click(screen.getByText('Exclusion reasons · 2'))
  fireEvent.change(screen.getByLabelText('Excluded language'), { target: { value: 'hindi' } })
  expect(screen.getByText('pending-hindi')).toBeTruthy()
  expect(screen.queryByText('pending-english')).toBeNull()
  expect(screen.queryByText('eligible-hindi')).toBeNull()
  expect(screen.getByText(/1 of 2 excluded cases/)).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Exclusion reason'), { target: { value: 'model_mismatch' } })
  expect(screen.getByText('No exclusions match these filters.')).toBeTruthy()
})
