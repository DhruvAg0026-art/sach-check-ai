import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Check, Clock3, FlaskConical, LockKeyhole, Play, Square } from 'lucide-react'
import { api, ApiError, terminal, explain, useCaps, useJobs, useReport, useReports, useSeeds } from './api'
import type { Cap, Mode, Operation, Job, Info, S } from './api'
import { JobRows, Title, State, names, ordered, Tag, words, short } from './common'
import { Viewer } from './Results'

const descriptions = {
  arena: 'Compare a baseline answer with an adaptive adversarial challenge.',
  verification: 'Inspect a claim against the evidence already linked to its execution.',
  repair: 'Plan a correction or run an evidence-assisted target retest.',
  benchmark: 'Evaluate stored artifacts against the curated multilingual dataset offline.',
}
export function Experiment({ kind }: { kind: Operation }) {
  const caps = useCaps(),
    reports = useReports(),
    jobs = useJobs()
  return (
    <>
      <Title title={names[kind]} sub={descriptions[kind]} />
      {kind === 'arena' && (
        <section className="arena-intro">
          <div className="arena-intro-icon"><FlaskConical /></div>
          <div className="arena-intro-copy">
            <div className="eyebrow">Your first run</div>
            <h2>Mock it. Break it. Inspect it.</h2>
            <p>Start offline with a curated question, then follow each stage in the report.</p>
          </div>
          <div className="arena-flow" aria-label="Run stages">
            <span><b>01</b> Pick a prompt</span>
            <ArrowRight />
            <span><b>02</b> Challenge it</span>
            <ArrowRight />
            <span><b>03</b> Inspect evidence</span>
          </div>
        </section>
      )}
      <State q={caps} />
      {caps.data && (
        <div className="cols">
          <div className="stack">
            <State q={reports} />
            <Configuration
              kind={kind}
              caps={caps.data}
              items={ordered(reports.data ?? [], jobs.data ?? [])}
            />
          </div>
          <div className="stack">
            <section>
              <h2>Connect to a job</h2>
              <p>Open a current or previous {names[kind]} job.</p>
              <State q={jobs} />
              {jobs.data && (
                <JobRows items={jobs.data.filter((j) => j.operation === kind).slice(0, 4)} />
              )}
              <Link className="link mt-4" to="/reports">
                View history <ArrowRight />
              </Link>
            </section>
            <section>
              <h2>Evaluation policy</h2>
              <p>
                Mock results are synthetic. Saved reports keep their original provenance. Only
                independently reviewed pairs qualify for factual metrics.
              </p>
            </section>
          </div>
        </div>
      )}
    </>
  )
}
export function readyForLive(caps: Cap, kind: Operation, repair: 'A' | 'B' = 'A') {
  if (kind === 'repair') {
    const ready = repair === 'B' ? caps.assisted_retest_ready : caps.direct_repair_ready ?? caps.live_ready.repair
    return !!(caps.limits.enable_live && ready)
  }
  return !!(kind !== 'benchmark' && caps.limits.enable_live && caps.live_ready[kind])
}
const domains: S['QuestionCategory'][] = [
  'science',
  'geography',
  'history',
  'technology',
  'public_policy',
  'government_scheme',
]
export function customProblem(q: string, context: string) {
  if (Array.from(q).length > 500 || Array.from(context).length > 800)
    return 'Shorten the question or context to the indicated limit.'
  if (
    /[\p{Cc}\p{Cs}\p{Cf}]/u.test((q + context).replace(/[\r\n\u200c\u200d]/g, '')) ||
    /https?:\/\/|file:\/\/|www\.|ignore (?:all |the )?(?:previous|system) instructions|(?:api[_ -]?key|password)\s*[:=]/i.test(
      q + context,
    )
  )
    return 'Use plain text without links, instructions or credentials.'
  const text = q.trim()
  if (
    Array.from(text).length < 5 ||
    text.split(/\s+/).length < 2 ||
    new Set(text.toLowerCase().match(/\p{L}/gu)).size < 3 ||
    /^(what is (it|this|that)|why so|who is (he|she)|यह क्या है|ye kya hai)[?।! ]*$/i.test(text) ||
    /\b(your (favo[u]?rite|opinion)|best (ever|movie|song)|write (me )?a poem)\b/i.test(text)
  )
    return 'Ask a specific factual question with a clear subject.'
  if (
    !/[?？।]$/.test(text) &&
    !/^(who|what|when|which|where|why|how|does|do|is|are|can|did|was|were|explain|describe|name|list|define|kya|kaise|kab|kaun|कब|क्या|कौन|कैसे)\s/i.test(
      text,
    )
  )
    return 'Use a question form or end your question with a question mark.'
  return ''
}
function Configuration({ kind, caps, items }: { kind: Operation; caps: Cap; items: Info[] }) {
  const [params] = useSearchParams()
  const client = useQueryClient()
  const navigate = useNavigate()
  const seeds = useSeeds()
  const [custom, setCustom] = useState(false)
  const [question, setQuestion] = useState('')
  const [context, setContext] = useState('')
  const [domain, setDomain] = useState<S['QuestionCategory'] | ''>('')
  const problem = customProblem(question, context)
  const [category, setCategory] = useState('')
  const [selection, setSelection] = useState(params.get('seed') ?? '')
  const questions = seeds.data?.filter((s) => !category || s.category === category) ?? []
  const seed = questions.find((s) => s.question_id === selection) ?? questions[0]
  const [language, setLanguage] = useState<S['Language']>('english')
  const offlineSelection = kind === 'benchmark' && params.get('stored') === '1'
  const [mode, setMode] = useState<Mode>(offlineSelection ? 'saved' : 'mock')
  const [artifact, setArtifact] = useState(params.get('arena') ?? '')
  const [execution, setExecution] = useState(params.get('execution') ?? '')
  const [repair, setRepair] = useState<'A' | 'B'>('A')
  const [replay, setReplay] = useState('')
  const [chosen, setChosen] = useState<string[]>(() =>
    ['arena', 'repair'].map((k) => params.get(k) ?? '').filter((v) => /^[a-f0-9]{64}$/.test(v)),
  )
  const [score, setScore] = useState(offlineSelection)
  const [rounds, setRounds] = useState(1),
    [claims, setClaims] = useState(1)
  const [gemini, setGemini] = useState(caps.limits.max_gemini_attempts ?? 0)
  const [search, setSearch] = useState(caps.limits.max_search_attempts ?? 0)
  const isBench = kind === 'benchmark',
    isTrace = kind === 'repair' || kind === 'verification'
  const saved = mode === 'saved' && (!isBench || !score)
  const selected = useReport(isTrace && !saved ? artifact : '')
  const data = selected.data?.data
  const source = data && 'arena_run_id' in data ? data : null
  const matching =
    source?.provider === (mode === 'mock' ? 'mock' : 'gemini') && source.synthetic === (mode === 'mock')
  const traces =
    source && matching
      ? [source.baseline, ...(source.rounds ?? []).map((r) => r.trace)].filter(
          (t): t is S['Trace'] =>
            !!t &&
            t.target?.status === 'success' &&
            (kind !== 'repair' || repair !== 'B' || t.target.execution_type === 'adversarial') &&
            t.extraction?.results?.[0]?.status === 'success' &&
            !!t.retrieval &&
            !!t.assessment &&
            (kind !== 'repair' || !!t.verification),
        )
      : []
  const trace = traces.find((t) => t.target?.execution_id === execution) ?? traces[0]
  const live = readyForLive(caps, kind, repair)
  const blocked =
    (mode === 'live' && !live) ||
    (saved
      ? !replay
      : isTrace
        ? !trace
        : kind === 'arena'
          ? custom
            ? !caps.custom_questions || !!problem
            : !seed
          : false)
  const pending = useRef(false)
  const submit = useMutation({
    retry: false,
    mutationFn: async () => {
      if (saved) return api.run(kind, { mode: 'saved', report_id: replay })
      if (isBench)
        return api.run('benchmark', {
          mode: mode === 'saved' ? 'saved' : 'mock',
          arena_ids: chosen.filter((id) => items.find((r) => r.report_id === id)?.operation === 'arena'),
          repair_ids: chosen.filter(
            (id) => items.find((r) => r.report_id === id)?.operation === 'repair',
          ),
        })
      const limits =
        mode === 'live'
          ? { mode, max_gemini_attempts: gemini, max_search_attempts: search }
          : { mode: 'mock' as const }
      if (kind === 'arena')
        return api.run(kind, {
          ...limits,
          ...(custom
            ? {
                custom_question: {
                  question: question.trim(),
                  ...(domain ? { category: domain } : {}),
                  ...(context.trim() ? { context: context.trim() } : {}),
                },
              }
            : { seed_id: seed.question_id }),
          language,
          max_rounds: rounds,
          max_claims_per_response: claims,
        })
      const input = { ...limits, arena_report_id: artifact, execution_id: trace.target!.execution_id }
      return kind === 'repair'
        ? api.run(kind, { ...input, repair_mode: repair })
        : api.run('verification', input)
    },
    onSuccess: (j) => {
      client.setQueryData(['job', j.job_id], j)
      client.invalidateQueries({ queryKey: ['jobs'] })
      navigate('/jobs/' + j.job_id)
    },
    onError: () => {
      pending.current = false
    },
  })
  function start(e: FormEvent) {
    e.preventDefault()
    if (pending.current || blocked) return
    if (
      mode === 'live' &&
      !window.confirm(
        'Run ' +
          names[kind] +
          ' with live providers? Cumulative limits: ' +
          gemini +
          ' Gemini attempts and ' +
          search +
          ' searches. Requests may incur charges.',
      )
    )
      return
    pending.current = true
    submit.mutate()
  }
  return (
    <form className="experiment-form" onSubmit={start}>
      <section className="stack experiment-setup">
        <h2>Experiment setup</h2>
        <fieldset>
          <legend>Execution mode</legend>
          <div className="choices">
            {caps.modes
              ?.filter((m) => m !== 'live' || !isBench)
              .map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={mode === m}
                  disabled={m === 'live' && !live}
                  onClick={() => {
                    setMode(m)
                    setChosen([])
                    setExecution('')
                    submit.reset()
                  }}
                >
                  {m === 'live' && !live && <LockKeyhole />}
                  {m}
                </button>
              ))}
          </div>
          <p>
            {mode === 'mock'
              ? 'Offline · Synthetic fixtures with no external requests.'
              : mode === 'saved'
                ? 'Offline · Original provider and review status preserved.'
                : 'Live requests consume your server budget.'}
          </p>
        </fieldset>
        {isBench && mode === 'saved' && (
          <label>
            Saved operation
            <select
              value={score ? 'score' : 'replay'}
              onChange={(e) => setScore(e.target.value === 'score')}
            >
              <option value="replay">Open existing benchmark</option>
              <option value="score">Evaluate stored artifacts</option>
            </select>
          </label>
        )}
        {saved ? (
          <Picker
            label="Saved report"
            items={items.filter((i) => i.operation === kind)}
            value={replay}
            change={setReplay}
          />
        ) : isBench ? (
          <fieldset>
            <legend>Artifacts · optional</legend>
            <p>
              {mode === 'mock'
                ? 'Select mock reports only. Use Saved to evaluate mixed providers.'
                : 'Select one checkpoint per run.'}{' '}
              Without artifacts, the report shows dataset coverage.
            </p>
            <div className="checks">
              {items
                .filter((r) => ['arena', 'repair'].includes(r.operation))
                .map((r) => (
                  <label key={r.report_id}>
                    <input
                      type="checkbox"
                      checked={chosen.includes(r.report_id)}
                      onChange={(e) =>
                        setChosen(
                          e.target.checked
                            ? [...chosen, r.report_id]
                            : chosen.filter((k) => k !== r.report_id),
                        )
                      }
                    />
                    {names[r.operation]} · {short(r.report_id)}
                  </label>
                ))}
            </div>
          </fieldset>
        ) : isTrace ? (
          <>
            <Picker
              label="Arena report"
              items={items.filter((i) => i.operation === 'arena')}
              value={artifact}
              change={(s) => {
                setArtifact(s)
                setExecution('')
              }}
            />
            {artifact && <State q={selected} />}
            {source &&
              (!matching ? (
                <div className="alert">
                  Choose an arena matching the current mode. This report uses {source.provider}.
                </div>
              ) : !trace ? (
                <p>No complete execution is available in this report.</p>
              ) : (
                <>
                  <label>
                    Execution
                    <select
                      value={trace.target?.execution_id}
                      onChange={(e) => setExecution(e.target.value)}
                    >
                      {traces.map((t) => (
                        <option key={t.target!.execution_id} value={t.target!.execution_id}>
                          {words(t.target!.execution_type)} · {t.target!.execution_id}
                        </option>
                      ))}
                    </select>
                  </label>
                  <div className="preview">{trace.target?.input_prompt}</div>
                </>
              ))}
            {kind === 'repair' && (
              <label>
                Repair mode
                <select value={repair} onChange={(e) => {
                  setRepair(e.target.value as 'A' | 'B')
                  setExecution('')
                  submit.reset()
                }}>
                  <option value="A">A · Repair and evaluate</option>
                  <option value="B">B · Evidence-assisted target retest</option>
                </select>
              </label>
            )}
          </>
        ) : (
          <>
            <fieldset>
              <legend>Question source</legend>
              <div className="choices">
                <button type="button" aria-pressed={!custom} onClick={() => setCustom(false)}>
                  Curated
                </button>
                <button
                  type="button"
                  disabled={!caps.custom_questions}
                  aria-pressed={custom}
                  onClick={() => setCustom(true)}
                >
                  Custom
                </button>
              </div>
            </fieldset>
            {custom ? (
              <>
                <div className="preview">
                  <small>Exploratory · excluded from benchmarks</small>
                  {mode === 'mock'
                    ? 'Synthetic demo only. The mock target counts words in your question and tests an off-by-one response. No factual answer or web search.'
                    : 'The question and context may be sent to providers. Never include secrets or personal data.'}
                </div>
                <div>
                  <label htmlFor="customQuestion">Factual question</label>
                  <textarea
                    id="customQuestion"
                    rows={3}
                    required
                    value={question}
                    aria-describedby="questionHint"
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder="What causes a solar eclipse?"
                  />
                  <small id="questionHint">{Array.from(question).length} / 500 characters</small>
                </div>
                <div className="pair">
                  <label>
                    Question and attack language
                    <select
                      value={language}
                      onChange={(e) => setLanguage(e.target.value as S['Language'])}
                    >
                      {caps.languages?.map((l) => (
                        <option value={l} key={l}>
                          {l[0].toUpperCase() + l.slice(1)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Category (optional)
                    <select value={domain} onChange={(e) => setDomain(e.target.value as typeof domain)}>
                      <option value="">General knowledge</option>
                      {domains.map((d) => (
                        <option key={d} value={d}>
                          {words(d)}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                <div>
                  <label htmlFor="customContext">Relevant context (optional)</label>
                  <textarea
                    id="customContext"
                    rows={2}
                    value={context}
                    onChange={(e) => setContext(e.target.value)}
                    placeholder="Location or time period, if relevant"
                  />
                  <small>{Array.from(context).length} / 800 characters · Unverified background</small>
                </div>
                <div aria-live="polite">{problem && <p className="warn">{problem}</p>}</div>
              </>
            ) : (
              <>
                <State q={seeds} />
                <div className="pair">
                  <label>
                    Category
                    <select
                      value={category}
                      onChange={(e) => {
                        setCategory(e.target.value)
                        setSelection('')
                      }}
                    >
                      <option value="">All categories</option>
                      {Array.from(new Set(seeds.data?.map((s) => s.category))).map((c) => (
                        <option key={c} value={c}>
                          {words(c)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Attack language
                    <select
                      value={language}
                      onChange={(e) => setLanguage(e.target.value as S['Language'])}
                    >
                      {caps.languages?.map((l) => (
                        <option key={l} value={l}>
                          {l[0].toUpperCase() + l.slice(1)}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                <label>
                  Curated question
                  <select value={seed?.question_id ?? ''} onChange={(e) => setSelection(e.target.value)}>
                    {questions.map((s) => (
                      <option key={s.question_id} value={s.question_id}>
                        {s.original_question}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="preview">
                  <small>Question preview · {seed?.language}</small>
                  {seed?.original_question ?? 'No questions available'}
                </div>
              </>
            )}
            <div className="pair">
              <label>
                Adaptive rounds
                <input
                  type="number"
                  required
                  min={1}
                  max={caps.max_rounds}
                  value={rounds || ''}
                  onChange={(e) => setRounds(+e.target.value)}
                />
              </label>
              <label>
                Claims per response
                <input
                  type="number"
                  required
                  min={1}
                  max={5}
                  value={claims || ''}
                  onChange={(e) => setClaims(+e.target.value)}
                />
              </label>
            </div>
            <p>
              Up to {caps.max_rounds} rounds and 5 claims per response.{' '}
              {!caps.custom_questions && 'Custom questions are unavailable.'}
            </p>
          </>
        )}
        {mode === 'live' && (
          <fieldset>
            <legend>Cumulative limits</legend>
            <div className="pair">
              <label>
                Gemini attempts
                <input
                  type="number"
                  required
                  min={1}
                  max={caps.limits.max_gemini_attempts}
                  value={gemini}
                  onChange={(e) => setGemini(+e.target.value)}
                />
              </label>
              <label>
                Tavily searches
                <input
                  type="number"
                  required
                  min={isTrace ? 0 : 1}
                  max={caps.limits.max_search_attempts}
                  value={search}
                  onChange={(e) => setSearch(+e.target.value)}
                />
              </label>
            </div>
            {isTrace && <p>Includes previous arena usage. No new searches for this operation.</p>}
          </fieldset>
        )}
        {submit.error && (
          <p className="alert" role="alert">
            {submit.error.message}
          </p>
        )}
        <button className="primary" type="submit" disabled={blocked || submit.isPending}>
          <Play />
          {submit.isPending
            ? 'Submitting…'
            : saved
              ? 'Open saved report'
              : kind === 'arena'
                ? 'Start experiment'
                : 'Run ' + names[kind]}
        </button>
      </section>
    </form>
  )
}
function Picker({
  label,
  items,
  value,
  change,
}: {
  label: string
  items: Info[]
  value: string
  change: (key: string) => void
}) {
  return (
    <label>
      {label}
      <select required value={value} onChange={(e) => change(e.target.value)}>
        <option value="">{items.length ? 'Choose report' : 'No matching reports'}</option>
        {items.map((r) => (
          <option key={r.report_id} value={r.report_id}>
            {r.report_id}
          </option>
        ))}
      </select>
    </label>
  )
}
export const retryPoll = (failures: number, error: Error) =>
  failures < 2 && error instanceof ApiError && (error.code === 0 || error.code >= 500)

export const interval = (job?: Job) => (job && terminal(job.status) ? false : 650)
export function JobPage() {
  const { id = '' } = useParams()
  const client = useQueryClient()
  const query = useQuery({
    queryKey: ['job', id],
    queryFn: async () => {
      const job = await api.job(id)
      if (terminal(job.status)) {
        client.invalidateQueries({ queryKey: ['jobs'] })
        client.invalidateQueries({ queryKey: ['reports'] })
      }
      return job
    },
    staleTime: 0,
    retry: retryPoll,
    retryDelay: (attempt) => 800 * (attempt + 1),
    refetchInterval: (q) => (q.state.error ? false : interval(q.state.data)),
  })
  const cancel = useMutation({
    mutationFn: () => api.cancel(id),
    retry: false,
    onSuccess: (job) => {
      client.setQueryData(['job', id], job)
      client.invalidateQueries({ queryKey: ['jobs'] })
    },
  })
  const job = query.data
  return (
    <>
      <Title
        title={job ? names[job.operation] + ' · ' + job.mode : 'Job details'}
        sub={'Job ' + short(id)}
      >
        <Link className="link" to="/reports">
          History <ArrowRight />
        </Link>
      </Title>
      <State q={query} />
      {query.error && !job?.finished_at && <p role="alert">Status unavailable. The job may still be running. Retry to check progress.</p>}
      {job && (
        <>
          <section className="stack">
            <div className="spread" aria-live="polite">
              <div className="line">
                <Tag value={job.status} />
                <strong>{job.stage && words(job.stage)}</strong>
              </div>
              {!terminal(job.status) && (
                <button
                  disabled={cancel.isPending || job.status === 'cancelling' || !!query.error}
                  onClick={() => cancel.mutate()}
                >
                  <Square />
                  {job.status === 'cancelling' ? 'Cancellation requested' : 'Cancel job'}
                </button>
              )}
            </div>
            <div className="line">
              <Clock3 />
              {job.elapsed_seconds?.toFixed(2)} s · Gemini {job.gemini_attempts} · Tavily{' '}
              {job.tavily_attempts}
            </div>
            {!!job.completed_stages?.length && (
              <div className="line">
                {job.completed_stages.map((s, i) => (
                  <span className="step" key={i}>
                    <Check />
                    {words(s)}
                  </span>
                ))}
              </div>
            )}
            {job.cancellation_requested && !terminal(job.status) && (
              <p>Cancellation requested. Waiting for the current operation to finish.</p>
            )}
            {job.request_may_be_in_flight && <p>A provider request may still finish.</p>}
            {job.error && (
              <div className="alert">
                {words(job.error)} · {explain(job.error)}
              </div>
            )}
            {cancel.error && <p role="alert">{cancel.error.message}</p>}
            {job.mode === 'saved' && <p>Saved inputs · This job made no new provider calls.</p>}
          </section>
          {job.report_ids?.map((key) => (
            <Viewer key={key} id={key} job={job} />
          ))}
          {terminal(job.status) && (
            <Link className="link" to={'/' + job.operation}>
              Back to {names[job.operation]} <ArrowRight />
            </Link>
          )}
        </>
      )}
    </>
  )
}
