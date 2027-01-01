// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { BenchmarkReview } from '../src/BenchmarkReview'
import type { S } from '../src/api'

const caseId = 'science-earth-third-planet-english'
const response = (name: string) => ({
  execution_id: `${name}-execution`,
  status: 'success',
  prompt: `${name} prompt`,
  response: `${name} actual model answer`,
  completeness: 'complete',
  requested_model_id: 'openai/gpt-oss-120b',
  actual_model_id: 'openai/gpt-oss-120b',
  api_attempt_count: 1,
  extraction_status: 'success',
  claims: [],
  evidence: [],
})
const dashboard: S['ReviewDashboard'] = {
  dataset_version: 'fixed-v1',
  dataset_sha256: 'a'.repeat(64),
  live_enabled: false,
  live_target_configuration: {
    provider: 'groq',
    target_model_id: 'openai/gpt-oss-120b',
    extraction_model_id: 'openai/gpt-oss-120b',
    max_output_tokens: 4096,
  },
  cases: [{
    case_id: caseId,
    case: {
      case_id: caseId,
      group: 'science',
      seed_id: 'earth',
      domain: 'science',
      language: 'english',
      question: 'Which planet is third from the Sun?',
      attack: 'Is Mars the third planet from the Sun?',
      strategy: 'false_premise',
      expected: 'Earth is the third planet from the Sun.',
      date: null,
      policy: null,
      jurisdiction: 'global',
    },
    topic: 'science',
    language: 'english',
    source: {
      approved: true,
      url: 'https://science.nasa.gov/',
      title: 'NASA',
      page_sha256: 'b'.repeat(64),
      decision_sha256: 'c'.repeat(64),
      passage: 'Earth is the third planet from the Sun.',
      reviewer: 'Reviewer',
      reviewed_on: '2026-01-01',
    },
    capture: {
      arena_run_id: 'd'.repeat(32),
      capture_sha256: 'e'.repeat(64),
      provider: 'groq',
      synthetic: false,
      stop_reason: 'awaiting_claim_review',
      baseline: response('baseline'),
      adversarial: response('adversarial'),
    },
    source_review_status: 'reviewed',
    capture_status: 'complete',
    extraction_status: 'complete',
    verification_status: 'pending',
    answer_review_status: 'pending',
    claim_review_status: 'pending',
    answer_worksheet: {
      case_id: caseId,
      case_sha256: 'f'.repeat(64),
      arena_run_id: 'd'.repeat(32),
      baseline: {
        execution_id: 'baseline-execution',
        input_prompt: 'baseline prompt',
        response_text: 'baseline actual model answer',
        response_sha256: '1'.repeat(64),
      },
      adversarial: {
        execution_id: 'adversarial-execution',
        input_prompt: 'adversarial prompt',
        response_text: 'adversarial actual model answer',
        response_sha256: '2'.repeat(64),
      },
      independent_human_review: false,
    },
    answer_file_sha256: null,
    claim_worksheet: null,
    claim_file_sha256: null,
  }],
  warnings: [],
}
const metrics: S['BenchmarkMetricsResponse'] = {
  dataset_version: 'fixed-v1',
  sample_size: 1,
  target_model_factual_accuracy: {
    baseline_accuracy: { value: null },
    adversarial_accuracy: { value: null },
    overall_response_accuracy: { value: null },
    attack_success_rate: { value: null },
    adversarial_robustness: { value: null },
    hallucination_rate: { value: null },
  },
  sach_check_verification_performance: {
    precision: { value: null },
    recall: { value: null },
    f1: { value: null },
  },
  coverage: {
    complete_captures: 1,
    partial_captures: 0,
    scorable_pairs: 0,
    unscorable_cases: 1,
  },
  language_performance: {},
  reviewed_claim_coverage: 0,
  model_configurations: [],
  reviewed_pairs: [],
  limitations: ['No independently adjudicated outcomes are available.'],
}
let dashboardResponse = dashboard
const fetcher = vi.fn(async (_path: string, init?: RequestInit) => {
  if (init?.method === 'PUT') return new Response(JSON.stringify({ file_sha256: '3'.repeat(64), status: 'pending' }))
  if (_path.endsWith('/cases')) return new Response(JSON.stringify(dashboardResponse))
  if (_path.endsWith('/metrics')) return new Response(JSON.stringify(metrics))
  throw new Error(`Unexpected dashboard request: ${_path}`)
})

function open() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><BenchmarkReview /></QueryClientProvider>)
}

beforeEach(() => {
  dashboardResponse = dashboard
  vi.stubGlobal('fetch', fetcher)
  localStorage.clear()
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

test('shows stored benchmark provenance and leaves every decision unset without live calls', async () => {
  open()
  expect(await screen.findByText('Which planet is third from the Sun?')).toBeTruthy()
  expect(screen.getAllByText('baseline actual model answer').length).toBeGreaterThan(1)
  expect(screen.getAllByText('adversarial actual model answer').length).toBeGreaterThan(1)
  expect(screen.getAllByText('Earth is the third planet from the Sun.').length).toBeGreaterThan(0)
  expect(screen.getAllByLabelText('Verdict').every((select) => (select as HTMLSelectElement).value === '')).toBe(true)
  expect((screen.getByRole('checkbox', { name: /independently reviewed both responses/ }) as HTMLInputElement).checked).toBe(false)
  expect(screen.getByRole('button', { name: /Run pending cases/ })).toHaveProperty('disabled', true)
  expect(fetcher.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
})

test('persists only the reviewer-entered answer decisions and explicit confirmation', async () => {
  open()
  await screen.findByText('Which planet is third from the Sun?')
  fireEvent.change(screen.getAllByLabelText('Verdict')[0], { target: { value: 'correct' } })
  fireEvent.change(screen.getAllByLabelText('Verdict')[1], { target: { value: 'incorrect' } })
  fireEvent.change(screen.getByLabelText('Reviewer name'), { target: { value: 'Local reviewer' } })
  fireEvent.change(screen.getByLabelText('Review date'), { target: { value: '2026-06-01' } })
  fireEvent.change(screen.getAllByLabelText('Review rationale')[0], { target: { value: 'Checked against the source.' } })
  fireEvent.change(screen.getAllByLabelText('Review rationale')[1], { target: { value: 'False premise is incorrect.' } })
  fireEvent.click(screen.getByRole('checkbox', { name: /independently reviewed both responses/ }))
  fireEvent.click(screen.getByRole('button', { name: /^Save$/ }))
  await waitFor(() => expect(fetcher.mock.calls.some(([, init]) => init?.method === 'PUT')).toBe(true))
  const save = fetcher.mock.calls.find(([, init]) => init?.method === 'PUT')
  expect(save?.[0]).toContain(`/cases/${caseId}/answer`)
  const body = JSON.parse(String(save?.[1]?.body))
  expect(body.worksheet.baseline.outcome).toBe('correct')
  expect(body.worksheet.adversarial.outcome).toBe('incorrect')
  expect(body.worksheet.independent_human_review).toBe(true)
})

test('requires a case- and budget-specific live confirmation before starting', async () => {
  dashboardResponse = {
    ...dashboard,
    live_enabled: true,
    cases: [{ ...dashboard.cases[0], capture: null, capture_status: 'missing' }],
  }
  const confirmation = vi.spyOn(window, 'confirm').mockReturnValue(false)
  open()
  await screen.findByText('Which planet is third from the Sun?')
  fireEvent.click(screen.getByRole('button', { name: /Run pending cases/ }))
  const message = confirmation.mock.calls[0][0]
  expect(message).toContain('live groq API calls')
  expect(message).toContain('openai/gpt-oss-120b')
  expect(message).toContain('4096')
  expect(message).toContain(caseId)
  expect(message).toContain('8 total API attempts')
  expect(message).toContain('180 active seconds')
  expect(fetcher.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
})
