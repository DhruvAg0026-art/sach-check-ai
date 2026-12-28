import type { S } from './api'
import { words } from './common'

// Segment at Unicode word boundaries. Keep memory bounded for long answers.
const segmenter = new Intl.Segmenter('und', { granularity: 'word' })
export function difference(before: string, after: string) {
  const parts = (text: string) => Array.from(segmenter.segment(text), (s) => s.segment)
  const a = parts(before),
    b = parts(after)
  let start = 0,
    end = 0
  while (start < a.length && a[start] === b[start]) start++
  while (end < Math.min(a.length, b.length) - start && a[a.length - end - 1] === b[b.length - end - 1])
    end++
  const old = a.slice(start, a.length - end),
    next = b.slice(start, b.length - end)
  const changes: { kind: 'same' | 'add' | 'remove'; text: string }[] = [
    { kind: 'same', text: a.slice(0, start).join('') },
  ]
  if ((old.length + 1) * (next.length + 1) > 300000) {
    changes.push({ kind: 'remove', text: old.join('') }, { kind: 'add', text: next.join('') })
  } else {
    const lcs = Array.from({ length: old.length + 1 }, () => new Uint32Array(next.length + 1))
    for (let i = old.length - 1; i >= 0; i--)
      for (let j = next.length - 1; j >= 0; j--)
        lcs[i][j] = old[i] === next[j] ? 1 + lcs[i + 1][j + 1] : Math.max(lcs[i + 1][j], lcs[i][j + 1])
    let i = 0,
      j = 0
    while (i < old.length || j < next.length) {
      if (old[i] === next[j]) {
        changes.push({ kind: 'same', text: old[i++] })
        j++
      } else if (j === next.length || (i < old.length && lcs[i + 1][j] >= lcs[i][j + 1]))
        changes.push({ kind: 'remove', text: old[i++] })
      else changes.push({ kind: 'add', text: next[j++] })
    }
  }
  changes.push({ kind: 'same', text: a.slice(a.length - end).join('') })
  return changes.filter((c) => c.text)
}
export function Diff({ report: d }: { report: S['RepairReport'] }) {
  const after = d.retest?.response ?? d.draft?.answer
  return (
    <>
      {after != null && (
        <div>
          <h3>Wording changes</h3>
          <p>
            <del>Removed</del> · <ins>Added</ins> · Editing alone does not demonstrate factual
            improvement.
          </p>
          <blockquote>
            {difference(d.original_response, after).map(({ text, kind }, i) =>
              kind === 'same' ? (
                text
              ) : kind === 'add' ? (
                <ins key={i}>{text}</ins>
              ) : (
                <del key={i}>{text}</del>
              ),
            )}
          </blockquote>
          {d.comparison?.preserved_qualifications?.map((q, i) => (
            <p key={i}>
              Preserved qualifier · <mark>{q}</mark>
            </p>
          ))}
          {Object.entries(d.comparison?.corrected ?? {}).map(([old, id]) => (
            <p key={old}>
              Changed claim · <del>{d.plan.find((p) => p.claim_id === old)?.claim_text ?? old}</del> →{' '}
              <ins>
                {d.extraction?.results?.flatMap((r) => r.claims ?? []).find((c) => c.claim_id === id)
                  ?.claim_text ?? id}
              </ins>
            </p>
          ))}
        </div>
      )}
      <div>
        <h3>Model-returned citations</h3>
        {!d.model_citations?.length && <p>No model citation recorded.</p>}
        {d.model_citations?.map((c, i) => (
          <p key={i}>
            {c.ref} · {c.quote ?? 'Reference only'} →{' '}
            {d.resolved_evidence_refs?.[c.ref] ?? 'No resolution recorded'}
          </p>
        ))}
        {d.raw_generated_response && (
          <details>
            <summary>Raw draft · {words(d.validation)}</summary>
            <pre>{d.raw_generated_response}</pre>
          </details>
        )}
      </div>
    </>
  )
}
