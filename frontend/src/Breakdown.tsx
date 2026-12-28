import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, Legend } from 'recharts'
import type { S } from './api'
export default function Breakdown({ languages }: { languages: S['BenchmarkReport']['per_language'] }) {
  const rows = Object.entries(languages).map(([language, m]) => ({
    language,
    Eligible: m.eligible,
    Excluded: m.excluded,
  }))
  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height={210}>
        <BarChart data={rows} layout="vertical">
          <XAxis tick={{ fill: 'var(--muted)' }} type="number" allowDecimals={false} />
          <YAxis tick={{ fill: 'var(--muted)' }} type="category" dataKey="language" width={76} />
          <Tooltip contentStyle={{ background: 'var(--panel)' }} cursor={false} />
          <Legend />
          <Bar
            isAnimationActive={false}
            dataKey="Eligible"
            stackId="cases"
            fill="var(--accent)"
            maxBarSize={22}
          />
          <Bar
            isAnimationActive={false}
            dataKey="Excluded"
            stackId="cases"
            fill="var(--bar)"
            maxBarSize={22}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
