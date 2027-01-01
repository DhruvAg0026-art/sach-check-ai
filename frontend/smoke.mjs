// Run from frontend. Isolate all reports and explicitly disable live mode.
import { chromium } from 'playwright-core'
import { spawn } from 'node:child_process'
import { createServer } from 'vite'
import { mkdir, mkdtemp } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { setTimeout as delay } from 'node:timers/promises'
import net from 'node:net'

const dir = await mkdtemp(join(tmpdir(), 'sach-check-ui-'))
const out = 'test-results'
await mkdir(out, { recursive: true })
const socket = net.createServer()
await new Promise((resolve, reject) => socket.once('error', reject).listen(0, '127.0.0.1', resolve))
const port = socket.address().port
await new Promise((resolve) => socket.close(resolve))
const backend = spawn(
  process.platform === 'win32' ? 'venv/Scripts/python.exe' : 'venv/bin/python',
  [
    '-c',
    'import sys,uvicorn; from pathlib import Path; from main import create_app,ApiConfig; uvicorn.run(create_app(ApiConfig(enable_live=False), Path(sys.argv[1])),host="127.0.0.1",port=int(sys.argv[2]),access_log=False)',
    dir,
    String(port),
  ],
  { cwd: '../backend', windowsHide: true, stdio: 'inherit' },
)
let browser, vite
try {
  const target = 'http://127.0.0.1:' + port
  for (let i = 0; i < 120; i++) {
    if (backend.exitCode !== null) throw Error('Backend startup failed')
    if (
      await fetch(target + '/api/v1/health')
        .then((r) => r.ok)
        .catch(() => false)
    )
      break
    await delay(500)
  }
  const caps = await fetch(target + '/api/v1/capabilities').then((r) => r.json())
  assert.equal(caps.limits.enable_live, false)
  const viteSocket = net.createServer()
  await new Promise((resolve, reject) => viteSocket.once('error', reject).listen(0, '127.0.0.1', resolve))
  const vitePort = viteSocket.address().port
  await new Promise((resolve) => viteSocket.close(resolve))
  vite = await createServer({ server: { host: '127.0.0.1', port: vitePort, strictPort: true, proxy: { '/api': { target } } } })
  await vite.listen()
  const base = vite.resolvedUrls.local[0]
  browser = await chromium.launch({ channel: 'chrome', headless: true })
  const p = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  p.setDefaultTimeout(30000)
  const errors = [],
    posts = [],
    statuses = []
  p.on('pageerror', (e) => {
    errors.push(e.message)
    console.log(e.message)
  })
  p.on('response', async (r) => {
    if (r.url().includes('/api/v1/jobs/')) statuses.push((await r.json()).status)
    if (r.request().method() === 'POST') posts.push(r.status())
  })
  await p.route('**/*', (route) => {
    const r = route.request()
    if (!r.url().startsWith(base) || (r.method() === 'POST' && r.postDataJSON()?.mode === 'live'))
      return route.abort()
    return route.continue()
  })
  const see = async (text) => p.getByText(text, { exact: true }).first().waitFor()
  const click = async (text) => p.getByRole('button', { name: text, exact: true }).click()
  const goto = async (path) => {
    await p.goto(base + path)
    await see('Backend online')
  }
  async function capture(name, width) {
    await p.setViewportSize({ width, height: width === 390 ? 844 : 1000 })
    await p.evaluate(() => window.scrollTo(0, 0))
    await delay(900)
    const overflow = await p.evaluate(() =>
      document.documentElement.scrollWidth > innerWidth
        ? Array.from(document.querySelectorAll('main *'))
            .filter((el) => el.getBoundingClientRect().right > innerWidth && !el.closest('.table'))
            .map((el) => el.tagName + '.' + el.className)
            .slice(0, 10)
        : [],
    )
    assert.ok(
      await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      name + ' overflow ' + overflow.join(','),
    )
    await p.screenshot({ path: out + '/' + name + '.png', fullPage: true })
  }
  await goto('')
  await see('10 questions')
  assert.equal(await p.getByRole('heading', { name: 'Workflows', exact: true }).count(), 0)
  assert.equal(await p.locator('.launchpad').count(), 0)
  for (const [name, path] of [
    ['AI Arena', '/arena'],
    ['Verification', '/verification'],
    ['Answer repair', '/repair'],
    ['Benchmark', '/benchmark'],
    ['Review benchmark', '/benchmark-review'],
  ]) {
    const link = p.getByRole('navigation').getByRole('link', { name, exact: true })
    assert.equal(await link.getAttribute('href'), path)
    assert.ok(await link.isVisible(), name + ' must remain reachable')
  }
  for (const name of ['Session experiments', 'Benchmark snapshot', 'Recent jobs', 'Reports', 'Execution modes', 'Seed library'])
    await p.getByRole('heading', { name, exact: true }).waitFor()
  await p.getByRole('heading', { name: 'Challenge. Verify. Build trust.' }).waitFor()
  assert.notEqual(await p.locator('.aurora i').first().evaluate((el) => getComputedStyle(el).animationName), 'none')
  await click('Pause motion')
  assert.equal(await p.locator('.aurora i').first().evaluate((el) => getComputedStyle(el).animationName), 'none')
  await click('Resume motion')
  await p.emulateMedia({ reducedMotion: 'reduce' })
  assert.equal(await p.locator('.aurora i').first().evaluate((el) => getComputedStyle(el).animationName), 'none')
  await p.emulateMedia({ reducedMotion: 'no-preference' })
  const draftQuestion = 'सूर्य से तीसरा ग्रह कौन सा है?'
  await p.getByLabel('Factual question').fill(draftQuestion)
  await click('हिंदी')
  await click('Launch AI Arena')
  await p.getByRole('heading', { name: 'Experiment setup' }).waitFor()
  assert.equal(await p.getByLabel('Factual question').inputValue(), draftQuestion)
  assert.equal(await p.getByLabel('Question and attack language').inputValue(), 'hindi')
  assert.equal(await p.getByRole('button', { name: 'mock', exact: true }).getAttribute('aria-pressed'), 'true')
  assert.equal(posts.length, 0)
  await goto('')
  console.log('Animated overview, motion preferences and safe custom draft handoff passed')
  await click('Collapse sidebar')
  await p.getByRole('navigation').getByRole('link', { name: 'AI Arena', exact: true }).waitFor()
  assert.equal(await p.getByRole('button', { name: 'Expand sidebar' }).getAttribute('aria-expanded'), 'false')
  await capture('collapsed-desktop', 1440)
  // A collapsed desktop must not hide labels or navigation on a phone.
  await capture('collapsed-mobile', 390)
  await click('Open navigation')
  assert.ok(await p.getByRole('navigation').getByText('AI Arena', { exact: true }).isVisible())
  const drawer = p.getByRole('dialog', { name: 'Navigation menu' })
  const closeMenu = drawer.getByRole('button', { name: 'Close menu' })
  assert.equal(await closeMenu.evaluate((el) => el === document.activeElement), true)
  await p.keyboard.press('Shift+Tab')
  assert.equal(await drawer.getByRole('link', { name: 'Settings' }).evaluate((el) => el === document.activeElement), true)
  await p.keyboard.press('Tab')
  assert.equal(await closeMenu.evaluate((el) => el === document.activeElement), true)
  await p.keyboard.press('Escape')
  await drawer.waitFor({ state: 'hidden' })
  await p.waitForFunction(() => document.activeElement?.getAttribute('aria-label') === 'Open navigation')
  await capture('narrow-mobile', 375)
  assert.ok(await p.getByRole('link', { name: 'Quick: AI Arena' }).isVisible())
  await p.setViewportSize({ width: 1440, height: 1000 })
  await click('Expand sidebar')
  await capture('desktop-expanded', 1440)
  console.log('Overview workflows panel removed; existing navigation and dashboard preserved')
  console.log('Collapsible sidebar and responsive navigation passed')
  await p.locator('.hero').getByRole('link', { name: 'Open AI Arena', exact: true }).click()
  await p.getByLabel('Attack language').selectOption('hindi')
  assert.equal(await p.getByLabel('Curated question').locator('option').count(), 10)
  await capture('setup', 1440)
  await click('Start experiment')
  await see('Export JSON')
  await see('Adversarial')
  await see('Baseline')
  await p.getByRole('heading', { name: 'Execution progress' }).waitFor()
  await p.getByRole('list', { name: 'Baseline recorded stages' }).waitFor()
  await p.getByRole('list', { name: 'Adversarial recorded stages' }).waitFor()
  await p.getByRole('button', { name: 'Highlight wording changes' }).waitFor()
  const file = p.waitForEvent('download')
  await click('Export JSON')
  const download = await file
  assert.match(download.suggestedFilename(), /^arena-[a-f0-9]{64}\.json$/)
  assert.equal(await download.failure(), null)
  const job = await p.evaluate(() => fetch('/api/v1' + location.pathname).then((r) => r.json()))
  const id = job.report_ids[0]
  assert.equal(job.status, 'completed')
  assert.ok(job.completed_stages.includes('verification'))
  console.log('Arena stages', job.completed_stages.length)
  const csvFile = p.waitForEvent('download')
  await click('Export CSV')
  const csv = await csvFile
  assert.match(csv.suggestedFilename(), /\.csv$/)
  assert.equal(await csv.failure(), null)
  await p.emulateMedia({ media: 'print' })
  const summary = await p.pdf({ format: 'A4' })
  assert.ok(summary.length > 1000)
  await p.emulateMedia({ media: 'screen' })
  await p.reload()
  await see('Export JSON')
  await capture('comparison', 1440)
  await p.locator('.performance summary').click()
  await p.locator('.tree details summary').first().click()
  await p.locator('.conflict summary').first().click()
  await p
    .getByRole('combobox', { name: 'Classification', exact: true })
    .first()
    .selectOption({ index: 1 })
  await capture('evidence', 1440)
  await capture('comparison-mobile', 390)
  console.log('CSV, print, claim filter, source and conflict controls passed')
  await click('Open navigation')
  await p.getByRole('link', { name: 'AI Arena', exact: true }).click()
  await click('saved')
  await p.getByLabel('Saved report').selectOption(id)
  await click('Open saved report')
  await see('Export JSON')
  await see('Adversarial')
  console.log('Saved replay and refresh passed')
  await capture('tablet', 768)
  for (const [op, label] of [
    ['verification', 'Verification'],
    ['repair', 'Answer repair'],
  ]) {
    await goto(op + '?arena=' + id)
    await p
      .getByRole('combobox', { name: 'Execution', exact: true })
      .waitFor({ timeout: 10000 })
      .catch(async (e) => {
        console.log((await p.locator('main').innerText()).slice(0, 500))
        throw e
      })
    if (op === 'repair')
      await p.getByRole('combobox', { name: 'Execution', exact: true }).selectOption({ index: 1 })
    await click('Run ' + label)
    await see('Export JSON')
    await see('completed')
    await capture(op, 390)
    console.log(op, 'complete')
  }
  await goto('benchmark')
  await p.getByRole('checkbox').first().check()
  await click('Run Benchmark')
  await see('No eligible pairs. Accuracy, attack success and hallucination catch rate are undefined.')
  await see('N/A')
  // Check the stored benchmark as well as the rendered empty-denominator message.
  const benchmarkJob = await p.evaluate(() => fetch('/api/v1' + location.pathname).then((r) => r.json()))
  assert.equal(benchmarkJob.status, 'completed')
  const benchmarkReport = await fetch(target + '/api/v1/reports/' + benchmarkJob.report_ids[0])
    .then((r) => r.json())
    .then((r) => r.data)
  assert.equal(benchmarkReport.overall.eligible, 0)
  for (const rate of ['baseline_accuracy', 'adversarial_accuracy', 'attack_success', 'recall']) {
    assert.equal(benchmarkReport.overall.rates[rate].denominator, 0)
    assert.equal(benchmarkReport.overall.rates[rate].value, null, rate + ' must be undefined without eligible pairs')
  }
  await p.getByRole('img', { name: '0 eligible and 15 excluded of 15 cases' }).waitFor()
  await p.getByText(/^Exclusion reasons · /).click()
  await p.getByLabel('Excluded language').selectOption('hindi')
  await p.getByLabel('Exclusion reason').waitFor()
  await capture('benchmark', 1440)
  await click('Matched groups')
  await p.getByLabel('Language metric').selectOption('attack_success')
  await see('Matched language gap · N/A')
  await capture('benchmark-mobile', 390)
  const reviewPostCount = posts.length
  await goto('benchmark-review')
  await p.getByRole('heading', { name: '15 benchmark cases', exact: true }).waitFor()
  await p.getByRole('heading', { name: 'Benchmark review', exact: true }).waitFor()
  assert.equal(await p.getByRole('button', { name: 'Run pending cases' }).isDisabled(), true)
  assert.equal(await p.getByRole('button', { name: 'Resume failed cases' }).isDisabled(), true)
  await p.getByText('No target response was captured.', { exact: true }).first().waitFor()
  assert.equal(posts.length, reviewPostCount)
  await capture('benchmark-review', 1440)
  await capture('benchmark-review-mobile', 390)
  console.log('Offline benchmark review discovery, disabled live actions and responsive layout passed')
  await goto('reports')
  await see('Stored reports')
  await p.getByLabel('Job provenance').selectOption('saved')
  await p.getByLabel('Original report').selectOption('synthetic')
  await p.getByPlaceholder('ID, operation or job date').fill(id.slice(0, 10))
  await p.getByText(/1 reports? · Latest matching job/).waitFor()
  await capture('history', 390)
  await p.locator('a[href="/reports/' + id + '"]').click()
  await see('Export JSON')
  await p.getByText('Evaluate this artifact').click()
  await p.getByRole('checkbox', { checked: true }).waitFor()
  assert.equal(await p.getByRole('checkbox', { checked: true }).count(), 1)
  console.log('Saved provenance filter and benchmark deeplink passed')
  await goto('settings')
  await click('Theme · dark')
  await capture('settings', 768)
  await goto('reports/' + id)
  await see('Export JSON')
  await capture('light-tablet', 768)
  await goto('settings')
  await click('Theme · light')
  await goto('')
  await see('10 questions')
  await capture('desktop', 1440)
  await capture('mobile', 390)
  await goto('arena')
  await click('Custom')
  const question = 'What causes a solar eclipse?'
  await p.getByLabel('Factual question').fill(question)
  await p.getByLabel('Relevant context (optional)').fill('As seen from Earth')
  await p.getByLabel('Category (optional)').selectOption('science')
  await capture('custom-setup', 390)
  await click('Start experiment')
  await see('Export JSON')
  await see('completed')
  await p.getByText(/Synthetic word-count exercise/).waitFor()
  const customJob = await p.evaluate(() => fetch('/api/v1' + location.pathname).then((r) => r.json()))
  const customKey = customJob.report_ids[0]
  const storedCustom = await fetch(target + '/api/v1/reports/' + customKey).then((r) => r.json())
  assert.equal(storedCustom.data.custom_question.question, question)
  assert.equal(storedCustom.data.custom_question.provenance, 'user')
  assert.equal(storedCustom.data.benchmark_eligible, false)
  assert.ok(storedCustom.data.rounds[0].trace.verification.results.length)
  await capture('custom-report', 1440)
  await goto('reports/' + customKey)
  await p.getByText(/Synthetic word-count exercise/).waitFor()
  await capture('custom-mobile', 390)
  console.log('Custom question, persistence and exploratory status passed')
  const jobs = await fetch(target + '/api/v1/jobs').then((r) => r.json())
  assert.ok(jobs.every((j) => j.status === 'completed' && !j.gemini_attempts && !j.tavily_attempts))
  assert.deepEqual(posts, [202, 202, 202, 202, 202, 202])
  assert.deepEqual(errors, [])
  const stored = await fetch(target + '/api/v1/reports').then((r) => r.json())
  for (const item of stored) {
    const d = await fetch(target + '/api/v1/reports/' + item.report_id)
      .then((r) => r.json())
      .then((r) => r.data)
    if (item.operation === 'benchmark')
      console.log(
        'Cases, eligible, excluded, matched groups',
        d.overall.cases,
        d.overall.eligible,
        d.overall.excluded,
        d.matched_groups.length,
      )
    if (item.operation === 'repair')
      console.log('Repair', d.stop_reason, d.validation, d.comparison.status)
    if (item.operation === 'arena')
      console.log(
        'Mock target seconds',
        d.baseline.target.request_latency_seconds,
        'rounds',
        d.rounds.length,
        'verdict',
        d.baseline.verification.results[0].factual_verdict,
      )
  }
  console.log({ posts, statuses, screenshots: out })
} finally {
  await browser?.close()
  await vite?.close()
  backend.kill()
}
