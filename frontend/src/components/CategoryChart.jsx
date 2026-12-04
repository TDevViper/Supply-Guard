import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { RISK_COLOR } from '../constants'

/** Real breakdown of the current feed: events per category, stacked by risk level. */
export function buildCategoryData(news) {
  const base = { weather: 0, war: 0, transport: 0, politics: 0 }
  const rows = Object.fromEntries(Object.keys(base).map(c => [c, { name: c, high: 0, medium: 0, low: 0 }]))
  news.forEach(n => { (rows[n.category] ||= { name: n.category, high: 0, medium: 0, low: 0 })[n.risk]++ })
  return Object.values(rows)
}

export default function CategoryChart({ data }) {
  return (
    <div>
      <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 16 }}>
        📈 RISK MIX BY CATEGORY
      </div>
      <ResponsiveContainer width="100%" height={180}>
        <BarChart data={data} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
          <XAxis dataKey="name" tick={{ fill: '#64748b', fontSize: 10, fontFamily: 'Space Mono,monospace' }} axisLine={false} tickLine={false} />
          <YAxis allowDecimals={false} tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
          <Tooltip cursor={{ fill: 'rgba(100,116,139,0.1)' }}
            contentStyle={{ background: 'var(--surface2)', border: '1px solid var(--border2)', borderRadius: 8, fontSize: 11, color: 'var(--text)', fontFamily: 'Space Mono,monospace' }} />
          <Legend wrapperStyle={{ fontSize: 10, fontFamily: 'Space Mono,monospace' }} />
          <Bar dataKey="high"   name="HIGH"   stackId="r" fill={RISK_COLOR.high} />
          <Bar dataKey="medium" name="MEDIUM" stackId="r" fill={RISK_COLOR.medium} />
          <Bar dataKey="low"    name="LOW"    stackId="r" fill={RISK_COLOR.low} radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
