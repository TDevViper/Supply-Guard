import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { RISK_COLOR } from '../constants'

export default function RegionRiskChart({ data }) {
  return (
    <div style={{ height: 280 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ left: 0, right: 8 }}>
          <XAxis type="number" domain={[0, 100]} hide />
          <YAxis type="category" dataKey="name" interval={0} tick={{ fill: '#94a3b8', fontSize: 10, fontFamily: 'Space Mono,monospace' }} width={130} />
          <Tooltip
            cursor={{ fill: 'rgba(100,116,139,0.1)' }}
            formatter={(v, _, p) => [`${p.payload.rawRisk.toUpperCase()} · ${v}/100 · ${p.payload.events} event(s)`, 'Risk']}
            contentStyle={{ background: 'var(--surface2)', border: '1px solid var(--border2)', borderRadius: 8, fontSize: 11, color: 'var(--text)' }}
          />
          <Bar dataKey="score" radius={[0, 6, 6, 0]}>
            {data.map((e, i) => <Cell key={i} fill={RISK_COLOR[e.rawRisk]} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
