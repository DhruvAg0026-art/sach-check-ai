import type { Report, Job, S } from './api'
import { claimRows, provenance, review, timings, mismatched } from './analytics'

export function csvCell(value: unknown) {
  const text = String(value ?? 'N/A')
  const dangerous =
    typeof value === 'string' && /^(?:[\s\p{Cf}\p{Cc}]*[=+\-@＝＋－＠]|[\t\r\n])/u.test(text)
  return '"' + (dangerous ? "'" : '') + text.replaceAll('"', '""') + '"'
}
export function exportCsv(report: Report, job?: Job) {
  const { data: d } = report
  const models = timings(d)
    .filter((r) => r.requested || r.actual)
    .map((r) =>
      [
        r.requested ?? 'N/A',
        r.actual ?? 'N/A',
        mismatched(r.requested, r.actual) ? 'mismatch' : !r.actual || !r.requested ? 'unknown' : 'match',
      ].join(' → '),
    )
  if ('dataset_version' in d) {
    for (const model of Object.values(d.historical_usage.models ?? {}))
      models.push(String(model.requested ?? 'N/A') + ' → ' + String(model.actual ?? 'N/A'))
  }
  const common = [
    'Report',
    'Origin',
    'Access',
    'Session status',
    'Report stop',
    'Models requested → actual → identity',
  ]
  const base = [
    report.report_id,
    provenance(d),
    job?.mode ?? 'stored',
    job?.status,
    'stop_reason' in d ? d.stop_reason : null,
    models.join('; ') || null,
  ]
  const lines: unknown[][] = []
  if ('dataset_version' in d) {
    const rates = Object.keys(d.overall.rates)
    lines.push([
      ...common,
      'Case',
      'Language',
      'Eligible',
      'Exclusions',
      'Synthetic',
      'Attempted',
      'Failed',
      'Baseline correct',
      'Adversarial correct',
      'Identity exclusions',
      ...rates.flatMap((k) => ['overall ' + k, k + ' numerator', k + ' denominator']),
    ])
    for (const o of d.observations)
      lines.push([
        ...base,
        o.case_id,
        o.language,
        o.eligible,
        o.reasons?.join('; '),
        o.synthetic,
        o.attempted,
        o.failed,
        o.baseline_correct,
        o.adversarial_correct,
        d.historical_usage.model_mismatches?.join('; '),
        ...rates.flatMap((k) => {
          const r = d.overall.rates[k]
          return [r.value, r.numerator, r.denominator]
        }),
      ])
  } else {
    lines.push([
      ...common,
      'Scope',
      'Target status',
      'Claim ID',
      'Text',
      'Quote',
      'Review',
      'Provisional',
      'Factual',
      'Review flags',
      'Eligible',
      'Provider error',
      'Repair validation',
      'Repair review',
    ])
    function append(
      scope: string,
      v?: S['VerificationReport'] | null,
      e?: S['ClaimExtractionReport'] | null,
      status?: string,
    ) {
      for (const row of claimRows(v, e)) {
        const { result: r, claim: c } = row
        lines.push([
          ...base,
          scope,
          status,
          row.id,
          c?.claim_text,
          c && 'source_quote' in c ? c.source_quote : null,
          review(row),
          r?.provisional_verdict,
          r?.factual_verdict,
          [
            ...(r?.benchmark_ineligibility_reasons ?? []),
            ...(r?.conflicts ?? []).filter((x) => x.requires_human_review).map((x) => x.category),
          ].join('; '),
          r?.benchmark_eligible,
          r?.provider_error_category,
          'original_target' in d ? d.validation : null,
          'original_target' in d ? d.review_status : null,
        ])
      }
    }
    if ('seed_id' in d) {
      append('Baseline', d.baseline?.verification, d.baseline?.extraction, d.baseline?.target?.status)
      for (const r of d.rounds ?? [])
        append('Round ' + r.number, r.trace?.verification, r.trace?.extraction, r.trace?.target?.status)
    } else if ('original_target' in d) {
      for (const p of d.plan)
        lines.push([
          ...base,
          'Original',
          d.original_target.status,
          p.claim_id,
          p.claim_text,
          p.original_span,
          p.original_extraction_review,
          p.provisional,
          p.verdict,
          p.review_required,
          false,
          null,
          d.validation,
          d.review_status,
        ])
      append('Recheck', d.verification, d.extraction, d.review_status)
    } else append('Verification', d)
  }
  return lines.length > 1 ? lines.map((row) => row.map(csvCell).join(',')).join('\r\n') : null
}
export function downloadFile(report: Report, csv?: string) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(
    new Blob([csv ? '\ufeff' + csv : JSON.stringify(report, null, 2)], {
      type: csv ? 'text/csv;charset=utf-8' : 'application/json',
    }),
  )
  link.download = report.operation + '-' + report.report_id + (csv ? '.csv' : '.json')
  link.click()
  URL.revokeObjectURL(link.href)
}
