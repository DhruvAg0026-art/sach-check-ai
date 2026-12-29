import { useState } from 'react'
import type { S } from './api'
import { ratio } from './analytics'
import { words } from './common'

export function Coverage({ metrics }: { metrics: Pick<S['Metrics'], 'cases' | 'eligible' | 'excluded'> }) {
  const { cases, eligible, excluded } = metrics
  const known = cases > 0 && eligible >= 0 && excluded >= 0 && eligible + excluded === cases
  return (
    <div className="coverage">
      <div className="spread">
        <strong>Evaluation coverage</strong>
        <span>{known ? eligible + ' / ' + cases : 'N/A'} eligible</span>
      </div>
      {known ? (
        <div
          className="coverage-track"
          role="img"
          aria-label={eligible + ' eligible and ' + excluded + ' excluded of ' + cases + ' cases'}
        >
          <span className="coverage-eligible" style={{ width: (eligible / cases) * 100 + '%' }} />
          <span className="coverage-excluded" style={{ width: (excluded / cases) * 100 + '%' }} />
        </div>
      ) : <p>No complete coverage denominator available.</p>}
      <div className="coverage-legend">
        <span><i className="coverage-eligible" /> Eligible · {eligible}</span>
        <span><i className="coverage-excluded" /> Excluded · {excluded}</span>
      </div>
    </div>
  )
}

export function RateMeter({ rate, label }: { rate?: S['Rate']; label: string }) {
  const measured = !!rate?.denominator && rate.value != null && rate.value >= 0 && rate.value <= 1
  return (
    <div className="rate-meter">
      <strong>{ratio(rate)}</strong>
      {measured ? (
        <meter aria-label={label} min={0} max={1} value={rate.value!} />
      ) : <small>No measured rate</small>}
    </div>
  )
}

export function ExclusionBrowser({ observations }: { observations: S['Observation'][] }) {
  const [language, setLanguage] = useState('')
  const [reason, setReason] = useState('')
  const excluded = observations.filter((row) => !row.eligible)
  const languages = Array.from(new Set(excluded.map((row) => row.language))).sort()
  const reasons = Array.from(new Set(excluded.flatMap((row) => row.reasons?.length ? row.reasons : ['unspecified']))).sort()
  const rows = excluded.filter((row) => (!language || row.language === language) &&
    (!reason || (row.reasons?.length ? row.reasons : ['unspecified']).includes(reason)))
  return (
    <details className="exclusion-browser">
      <summary>Exclusion reasons · {excluded.length}</summary>
      <div className="filters">
        <label>Excluded language
          <select value={language} onChange={(event) => setLanguage(event.target.value)}>
            <option value="">All languages</option>
            {languages.map((lang) => <option value={lang} key={lang}>{words(lang)}</option>)}
          </select>
        </label>
        <label>Exclusion reason
          <select value={reason} onChange={(event) => setReason(event.target.value)}>
            <option value="">All reasons</option>
            {reasons.map((value) => <option value={value} key={value}>{words(value)}</option>)}
          </select>
        </label>
      </div>
      <p>{rows.length} of {excluded.length} excluded cases · Filters do not change benchmark metrics.</p>
      {rows.map((row, i) => (
        <article key={row.case_id + ':' + i}>
          <div className="spread"><strong>{row.case_id}</strong><small>{words(row.language)}</small></div>
          <p>{row.reasons?.map(words).join(' · ') || 'No reason provided'}</p>
        </article>
      ))}
      {!rows.length && <p>No exclusions match these filters.</p>}
    </details>
  )
}
