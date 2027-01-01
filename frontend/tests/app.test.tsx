// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { api, terminal } from '../src/api'
import type { Job, Cap } from '../src/api'
import { App } from '../src/App'
import { interval, readyForLive } from '../src/Experiment'
import { readOverviewDraft } from '../src/OverviewLaunch'
import { Response as Target, percent, safeLink } from '../src/Results'

const key = 'a'.repeat(64),
  id = 'b'.repeat(32)
const caps: Cap = {
  modes: ['mock', 'saved', 'live'],
  languages: ['english', 'hindi', 'hinglish'],
  max_rounds: 3,
  providers_configured: {},
  limits: { enable_live: false },
  live_ready: { arena: false, benchmark: false, verification: false, repair: false },
}
const job: Job = {
  job_id: id,
  status: 'running',
  mode: 'mock',
  operation: 'arena',
  stage: 'extraction',
  created_at: '2026-01-01T00:00:00Z',
}
const respond = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status })
const fetcher = vi.fn(async (path: string, init?: RequestInit) => {
  if (path.endsWith('cancel'))
    return respond({ ...job, status: 'cancelling', cancellation_requested: true })
  if (init?.method === 'POST') return respond(job, 202)
  if (path.endsWith('health')) return respond({ status: 'ok' })
  if (path.endsWith('capabilities')) return respond(caps)
  if (path.endsWith('seeds'))
    return respond([
      {
        question_id: 'earth',
        category: 'science',
        language: 'english',
        original_question: 'Where is Earth?',
      },
      {
        question_id: 'ocean',
        category: 'geography',
        language: 'english',
        original_question: 'Largest ocean?',
      },
    ])
  if (path.endsWith('reports')) return respond([{ operation: 'arena', report_id: key }])
  if (path.endsWith(key))
    return respond({
      operation: 'arena',
      report_id: key,
      data: { seed_id: 'earth', synthetic: true, rounds: [], baseline: {} },
    })
  if (path.endsWith(id)) return respond(job)
  return respond([])
})
function open(path = '/arena') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}
beforeEach(() => {
  vi.stubGlobal('fetch', fetcher)
  vi.stubGlobal('scrollTo', vi.fn())
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})
const posts = () => fetcher.mock.calls.filter(([, init]) => init?.method === 'POST')
test('overview omits redundant workflows while preserving navigation and dashboard', async () => {
  open('/')
  await screen.findByText('Backend online')
  expect(screen.queryByRole('heading', { name: 'Workflows' })).toBeNull()
  for (const [name, path] of [
    ['AI Arena', '/arena'],
    ['Verification', '/verification'],
    ['Answer repair', '/repair'],
    ['Benchmark', '/benchmark'],
    ['History', '/reports'],
    ['Settings', '/settings'],
    ['Open AI Arena', '/arena'],
    ['Open reports', '/reports'],
  ]) {
    expect(screen.getByRole('link', { name }).getAttribute('href')).toBe(path)
  }
  for (const name of [
    'Challenge. Verify. Build trust.', 'Session experiments', 'Benchmark snapshot',
    'Recent jobs', 'Reports', 'Execution modes', 'Seed library',
  ]) {
    expect(screen.getByRole('heading', { name })).toBeTruthy()
  }
  expect(posts()).toHaveLength(0)
})
test('overview launcher prefills a custom draft without spending API budget', async () => {
  vi.stubGlobal('fetch', (path: string, init?: RequestInit) =>
    path.endsWith('capabilities') ? respond({ ...caps, custom_questions: true }) : fetcher(path, init),
  )
  open('/')
  const launch = await screen.findByRole('button', { name: 'Launch AI Arena' }) as HTMLButtonElement
  await waitFor(() => expect((screen.getByLabelText('Factual question') as HTMLTextAreaElement).disabled).toBe(false))
  expect(launch.disabled).toBe(true)
  fireEvent.change(screen.getByLabelText('Factual question'), { target: { value: 'What is it?' } })
  expect(launch.disabled).toBe(true)
  const question = 'सूर्य से तीसरा ग्रह कौन सा है?'
  fireEvent.change(screen.getByLabelText('Factual question'), { target: { value: question } })
  fireEvent.click(screen.getByRole('button', { name: 'हिंदी' }))
  expect(launch.disabled).toBe(false)
  fireEvent.click(launch)
  await screen.findByRole('heading', { name: 'Experiment setup' })
  expect((screen.getByLabelText('Factual question') as HTMLTextAreaElement).value).toBe(question)
  expect((screen.getByLabelText('Question and attack language') as HTMLSelectElement).value).toBe('hindi')
  expect(screen.getByRole('button', { name: 'mock' }).getAttribute('aria-pressed')).toBe('true')
  expect(posts()).toHaveLength(0)
  fireEvent.click(screen.getByRole('button', { name: 'Start experiment' }))
  await waitFor(() => expect(posts()).toHaveLength(1))
  const sent = JSON.parse(String(posts()[0][1]?.body))
  expect(sent.custom_question.question).toBe(question)
  expect(sent.mode).toBe('mock')
  expect(sent.language).toBe('hindi')
})
test('overview draft rejects invalid or unsupported state instead of bypassing setup', () => {
  const allowed = { ...caps, custom_questions: true }
  const draft = { overviewDraft: { question: 'What causes a solar eclipse?', language: 'english' } }
  expect(readOverviewDraft(draft, allowed)).toEqual(draft.overviewDraft)
  expect(readOverviewDraft(draft, caps)).toBeNull()
  expect(readOverviewDraft(draft, { ...allowed, modes: ['live'] })).toBeNull()
  expect(readOverviewDraft({ overviewDraft: { question: 'What is it?', language: 'english' } }, allowed)).toBeNull()
  expect(readOverviewDraft({ overviewDraft: { question: draft.overviewDraft.question, language: 'unknown' } }, allowed)).toBeNull()
})
test('overview launcher stays disabled without custom-question support; motion can pause', async () => {
  localStorage.removeItem('sach-motion')
  open('/')
  await screen.findByText('Backend online')
  expect((screen.getByRole('button', { name: 'Launch AI Arena' }) as HTMLButtonElement).disabled).toBe(true)
  const pause = screen.getByRole('button', { name: 'Pause motion' })
  fireEvent.click(pause)
  expect(document.querySelector('.shell')?.getAttribute('data-motion')).toBe('off')
  expect(localStorage.getItem('sach-motion')).toBe('off')
  fireEvent.click(screen.getByRole('button', { name: 'Resume motion' }))
  expect(document.querySelector('.shell')?.getAttribute('data-motion')).toBe('on')
  localStorage.removeItem('sach-motion')
  expect(posts()).toHaveLength(0)
})
test('mobile navigation traps keyboard focus and restores it when dismissed', async () => {
  vi.stubGlobal('matchMedia', vi.fn(() => ({
    matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn(),
  })))
  open('/')
  await screen.findByText('Backend online')
  const trigger = screen.getByRole('button', { name: 'Open navigation' })
  const previousOverflow = document.body.style.overflow
  trigger.focus()
  fireEvent.click(trigger)
  expect(screen.getByRole('dialog', { name: 'Navigation menu' })).toBeTruthy()
  const close = screen.getByRole('button', { name: 'Close menu' })
  const last = screen.getByRole('link', { name: 'Settings' })
  expect(document.activeElement).toBe(close)
  expect(document.body.style.overflow).toBe('hidden')
  fireEvent.keyDown(close, { key: 'Tab', shiftKey: true })
  expect(document.activeElement).toBe(last)
  fireEvent.keyDown(last, { key: 'Tab' })
  expect(document.activeElement).toBe(close)
  fireEvent.keyDown(close, { key: 'Escape' })
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(document.body.style.overflow).toBe(previousOverflow)
  await waitFor(() => expect(document.activeElement).toBe(trigger))
  expect(posts()).toHaveLength(0)
})
test('category and multilingual mock request, duplicate disabled', async () => {
  open()
  const button = await screen.findByText('Start experiment')
  fireEvent.change(screen.getByLabelText('Category'), { target: { value: 'geography' } })
  fireEvent.change(screen.getByLabelText('Attack language'), { target: { value: 'hinglish' } })
  fireEvent.click(button)
  fireEvent.click(button)
  await screen.findByText('Cancel job')
  expect(posts()).toHaveLength(1)
  expect(posts()[0][0]).toBe('/api/v1/arena/run')
  expect(JSON.parse(String(posts()[0][1]?.body))).toEqual({
    mode: 'mock',
    seed_id: 'ocean',
    language: 'hinglish',
    max_rounds: 1,
    max_claims_per_response: 1,
  })
})
test('saved replay sends only original ID and mode', async () => {
  open()
  fireEvent.click(await screen.findByText('saved'))
  fireEvent.change(screen.getByLabelText('Saved report'), { target: { value: key } })
  fireEvent.click(screen.getByText('Open saved report'))
  await waitFor(() => expect(posts()).toHaveLength(1))
  expect(JSON.parse(String(posts()[0][1]?.body))).toEqual({ report_id: key, mode: 'saved' })
})
test('live requires both server and operation readiness', async () => {
  open()
  expect(((await screen.findByText('live')) as HTMLButtonElement).disabled).toBe(true)
  const server = { ...caps, limits: { enable_live: true } }
  expect(readyForLive(server, 'arena')).toBe(false)
  expect(readyForLive({ ...server, live_ready: { ...caps.live_ready, arena: true } }, 'arena')).toBe(
    true,
  )
  expect(readyForLive(server, 'benchmark')).toBe(false)
})
test('poll only while active', () => {
  for (const status of ['queued', 'running', 'cancelling'] as const)
    expect(interval({ ...job, status })).toBeGreaterThan(0)
  for (const status of ['completed', 'failed', 'partial', 'cancelled'] as const) {
    expect(terminal(status)).toBe(true)
    expect(interval({ ...job, status })).toBe(false)
  }
})
test('declining live confirmation sends no request', async () => {
  const original = fetcher.getMockImplementation()!
  const live = {
    ...caps,
    limits: { enable_live: true, max_gemini_attempts: 3, max_search_attempts: 1 },
    live_ready: { ...caps.live_ready, arena: true },
  }
  vi.stubGlobal('fetch', (path: string, init?: RequestInit) =>
    path.endsWith('capabilities') ? respond(live) : original(path, init),
  )
  const confirm = vi.fn(() => false)
  vi.stubGlobal('confirm', confirm)
  open()
  fireEvent.click(await screen.findByText('live'))
  fireEvent.click(screen.getByText('Start experiment'))
  expect(confirm).toHaveBeenCalledOnce()
  expect(posts()).toHaveLength(0)
})
test('server restart offers report history', async () => {
  const original = fetcher.getMockImplementation()!
  vi.stubGlobal('fetch', (path: string) =>
    path.endsWith(id) ? respond({ error: 'job_not_found' }, 404) : original(path),
  )
  open('/jobs/' + id)
  await screen.findByText(/server may have restarted/)
  expect(screen.getByRole('button', { name: 'Retry' })).toBeTruthy()
})
test('cancellation remains pending until backend confirms', async () => {
  open('/jobs/' + id)
  fireEvent.click(await screen.findByText('Cancel job'))
  await screen.findByText('Cancellation requested')
  expect(posts()[0][0]).toBe('/api/v1/jobs/' + id + '/cancel')
  expect(screen.queryByText('cancelled')).toBeNull()
})
test.each(['partial', 'failed', 'cancelled'])('%s keeps the report accessible', async (status) => {
  const original = fetcher.getMockImplementation()!
  vi.stubGlobal('fetch', (path: string) =>
    path.endsWith(id) ? respond({ ...job, status, report_ids: [key] }) : original(path),
  )
  open('/jobs/' + id)
  await screen.findByText('Export JSON')
  expect(screen.getAllByText('No executed prompt')).toHaveLength(2)
  expect(screen.getByText(status)).toBeTruthy()
})
test('missing target has no fabricated result', () => {
  render(<Target title="Adversarial" />)
  expect(screen.getByText('No response available')).toBeTruthy()
  expect(screen.queryByText('success')).toBeNull()
})
test('undefined metrics stay distinct from measured zero', () => {
  expect(percent({ value: null, denominator: 0, numerator: 0 })).toBe('N/A')
  expect(percent({ value: 0, denominator: 2, numerator: 0 })).toBe('0.0%')
  expect(percent(undefined)).toBe('N/A')
})
test('unsafe source links are never activated', () => {
  expect(safeLink('javascript:alert(1)')).toBeUndefined()
  expect(safeLink('file:///private')).toBeUndefined()
  expect(safeLink('https://example.org/')).toBe('https://example.org/')
})
test('backend disconnection has a recovery action', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('sensitive internal detail')))
  open()
  await screen.findByText('reconnect')
  expect(screen.queryByText(/sensitive internal/)).toBeNull()
})
test.each([422, 429, 503])('HTTP %i sanitized without POST retry', async (code) => {
  fetcher.mockResolvedValueOnce(respond({ detail: 'sensitive' }, code))
  await expect(api.run('arena', { seed_id: 'earth' })).rejects.toMatchObject({
    code,
    message: expect.not.stringContaining('sensitive'),
  })
  expect(posts()).toHaveLength(1)
})
test('opaque IDs only', async () => {
  await expect(async () => api.report('../.env')).rejects.toThrow('Invalid identifier')
  expect(fetcher).not.toHaveBeenCalled()
})

test('custom source requires explicit backend support', async () => {
  open()
  expect(((await screen.findByText('Custom')) as HTMLButtonElement).disabled).toBe(true)
  expect(screen.queryByLabelText('Factual question')).toBeNull()
})

test('custom source sends only the selected exploratory inputs and preserves Unicode', async () => {
  vi.stubGlobal('fetch', (path: string, init?: RequestInit) =>
    path.endsWith('capabilities') ? respond({ ...caps, custom_questions: true }) : fetcher(path, init),
  )
  open()
  fireEvent.click(await screen.findByText('Custom'))
  const button = screen.getByText('Start experiment') as HTMLButtonElement
  expect(button.disabled).toBe(true)
  const input = screen.getByLabelText('Factual question')
  fireEvent.change(input, { target: { value: 'What is it?' } })
  expect(button.disabled).toBe(true)
  fireEvent.change(input, { target: { value: 'a'.repeat(501) } })
  expect(button.disabled).toBe(true)
  const question = 'भारत का संविधान कब लागू हुआ?'
  fireEvent.change(input, { target: { value: question } })
  fireEvent.change(screen.getByLabelText('Relevant context (optional)'), { target: { value: 'भारत' } })
  fireEvent.change(screen.getByLabelText('Question and attack language'), { target: { value: 'hindi' } })
  fireEvent.change(screen.getByLabelText('Category (optional)'), { target: { value: 'history' } })
  expect(screen.getByText(/Synthetic demo only/)).toBeTruthy()
  fireEvent.click(button)
  await waitFor(() => expect(posts()).toHaveLength(1))
  const sent = JSON.parse(String(posts()[0][1]?.body))
  expect(sent.seed_id).toBeUndefined()
  expect(sent.custom_question).toEqual({ question, category: 'history', context: 'भारत' })
  expect(sent.language).toBe('hindi')
  expect(sent.mode).toBe('mock')
})


test('assisted retest readiness is independent of draft generation', () => {
  const server = { ...caps, limits: { enable_live: true }, assisted_retest_ready: true, direct_repair_ready: false }
  expect(readyForLive(server, 'repair', 'B')).toBe(true)
  expect(readyForLive(server, 'repair', 'A')).toBe(false)
  expect(readyForLive({ ...server, limits: caps.limits }, 'repair', 'B')).toBe(false)
})

test('poll retries stop after two transient GET failures', async () => {
  const { retryPoll } = await import('../src/Experiment')
  const { ApiError } = await import('../src/api')
  expect(retryPoll(0, new ApiError(0, 'offline'))).toBe(true)
  expect(retryPoll(1, new ApiError(503, 'temporary'))).toBe(true)
  expect(retryPoll(2, new ApiError(503, 'temporary'))).toBe(false)
  expect(retryPoll(0, new ApiError(404, 'gone'))).toBe(false)
})

test('truncation warning keeps the original partial answer visible', () => {
  const target = { completeness: 'incomplete', status: 'incomplete', finish_reason: 'MAX_TOKENS', raw_response: 'partial text' }
  render(<Target trace={{ target } as unknown as import('../src/api').S['Trace']} title="Baseline" />)
  expect(screen.getByRole('alert').textContent).toContain('MAX_TOKENS')
  expect(screen.getByText('partial text')).toBeTruthy()
})


test('switching to assisted retesting removes the baseline selection', async () => {
  const trace = (execution_type: string) => ({
    target: { execution_type, execution_id: execution_type, status: 'success', input_prompt: execution_type },
    extraction: { results: [{ status: 'success' }] }, retrieval: {}, assessment: {}, verification: {},
  })
  vi.stubGlobal('fetch', (path: string, init?: RequestInit) => path.endsWith(key)
    ? Promise.resolve(respond({ operation: 'arena', report_id: key, data: {
      arena_run_id: 'arena', provider: 'mock', synthetic: true,
      baseline: trace('baseline'), rounds: [{ trace: trace('adversarial') }],
    } }))
    : fetcher(path, init))
  open('/repair?arena=' + key)
  const select = await screen.findByLabelText('Execution') as HTMLSelectElement
  expect(select.value).toBe('baseline')
  fireEvent.change(screen.getByLabelText('Repair mode'), { target: { value: 'B' } })
  expect(select.value).toBe('adversarial')
  expect(select.options).toHaveLength(1)
})

test('desktop sidebar collapse preserves named links and route state', async () => {
  open('/')
  await screen.findByText('Backend online')
  const collapse = screen.getByRole('button', { name: 'Collapse sidebar' })
  fireEvent.click(collapse)
  expect(screen.getByRole('button', { name: 'Expand sidebar' }).getAttribute('aria-expanded')).toBe('false')
  const arena = screen.getByRole('link', { name: 'AI Arena' })
  fireEvent.click(arena)
  expect(arena.getAttribute('aria-current')).toBe('page')
  expect(await screen.findByText('Start experiment')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Expand sidebar' }))
  expect(screen.getByRole('button', { name: 'Collapse sidebar' }).getAttribute('aria-expanded')).toBe('true')
  expect(posts()).toHaveLength(0)
})
