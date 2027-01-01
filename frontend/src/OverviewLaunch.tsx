import { useState } from 'react'
import type { CSSProperties, FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  FlaskConical,
  ListChecks,
  Search,
  ShieldCheck,
  MessageSquare,
} from 'lucide-react'
import type { Cap, S } from './api'
import { customProblem } from './customQuestion'
import { ClickSpark, SpotlightCard } from './Motion'

export type OverviewDraft = { question: string; language: S['Language'] }
export const readOverviewDraft = (state: unknown, caps: Cap): OverviewDraft | null => {
  if (
    !caps.custom_questions ||
    !caps.modes?.includes('mock') ||
    !state ||
    typeof state !== 'object' ||
    !('overviewDraft' in state)
  )
    return null
  const draft = state.overviewDraft
  if (
    !draft ||
    typeof draft !== 'object' ||
    !('question' in draft) ||
    !('language' in draft) ||
    typeof draft.question !== 'string' ||
    typeof draft.language !== 'string' ||
    !caps.languages?.includes(draft.language as S['Language']) ||
    customProblem(draft.question, '')
  )
    return null
  return { question: draft.question.trim(), language: draft.language as S['Language'] }
}

const labels: Record<S['Language'], string> = {
  english: 'English',
  hindi: 'हिंदी',
  hinglish: 'Hinglish',
}

export function OverviewLaunch({ caps }: { caps?: Cap }) {
  const [question, setQuestion] = useState('')
  const [language, setLanguage] = useState<S['Language']>('english')
  const navigate = useNavigate()
  const available = !!(caps?.custom_questions && caps.modes?.includes('mock'))
  const chosenLanguage = caps?.languages?.includes(language) ? language : caps?.languages?.[0]
  const problem = customProblem(question, '')
  function open(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!available || problem || !chosenLanguage) return
    // State is local navigation only, not included in the URL or submitted.
    navigate('/arena', {
      state: { overviewDraft: { question: question.trim(), language: chosenLanguage } },
    })
  }
  return (
    <SpotlightCard className="quick-launch">
      <h2>
        <FlaskConical aria-hidden="true" /> Start an evaluation
      </h2>
      <form onSubmit={open}>
        <label htmlFor="overview-question">Factual question</label>
        <textarea
          id="overview-question"
          rows={2}
          placeholder="Which planet is third from the Sun?"
          value={question}
          disabled={!available}
          onChange={(e) => setQuestion(e.target.value)}
          aria-describedby="launch-hint"
        />
        <ClickSpark className="quick-controls">
          <fieldset>
            <legend>Attack language</legend>
            <div className="choices">
              {(caps?.languages ?? []).map((l) => (
                <button
                  key={l}
                  type="button"
                  disabled={!available}
                  aria-pressed={chosenLanguage === l}
                  onClick={() => setLanguage(l)}
                >
                  {labels[l] ?? l}
                </button>
              ))}
            </div>
          </fieldset>
          <div className="quick-actions">
            <small className="mock-label">
              <span /> Mock · offline
            </small>
            <button
              className="primary"
              type="submit"
              disabled={!available || !!problem || !chosenLanguage}
            >
              Launch AI Arena <ArrowRight aria-hidden="true" />
            </button>
          </div>
        </ClickSpark>
        <small id="launch-hint">
          {!available
            ? 'Custom questions are unavailable. Open AI Arena to use curated questions.'
            : question.trim() && problem
              ? problem
              : 'Review the setup before starting. No API call is made here.'}
        </small>
      </form>
    </SpotlightCard>
  )
}

const stages = [
  { name: 'Challenge model', Icon: MessageSquare },
  { name: 'Extract claims', Icon: ListChecks },
  { name: 'Retrieve evidence', Icon: Search },
  { name: 'Verify claims', Icon: ShieldCheck },
]
export function PipelineOverview() {
  return (
    <SpotlightCard className="pipeline-overview">
      <h2>Verification pipeline</h2>
      <ol aria-label="Evaluation workflow" className="overview-flow">
        {stages.map(({ name, Icon }, i) => (
          <li key={name} style={{ '--step-delay': i * 110 + 180 + 'ms' } as CSSProperties}>
            <span className="flow-icon">
              <Icon aria-hidden="true" />
            </span>
            <span>{name}</span>
          </li>
        ))}
      </ol>
      <small>Each run records its actual stages and evidence.</small>
    </SpotlightCard>
  )
}
