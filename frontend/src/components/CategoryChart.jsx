import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { RISK_COLOR, buildCategoryData } from '../constants'

export { buildCategoryData }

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
