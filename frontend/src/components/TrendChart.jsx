import { AreaChart, Area, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { RISK_COLOR } from '../constants'

export default function TrendChart({ trend, mock }) {
  const activeDays = trend?.active_days ?? 0
  const series = (trend?.series ?? []).map(pt => ({ ...pt, label: pt.date.slice(5) }))

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
        <span style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2 }}>
          📉 7-DAY RISK TREND
        </span>
        {trend && (
          <span style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted2)' }}>
            {activeDays} / {trend.days} DAYS WITH DATA
          </span>
        )}
      </div>

      {mock || !trend || activeDays < 2 ? (
        <div
          data-testid="trend-collecting"
          style={{
            height: 180,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 6,
            borderRadius: 12,
            border: '1px dashed var(--border2)',
            background: 'var(--bg2)',
            padding: '1rem',
            textAlign: 'center',
          }}
        >
          <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text2)', fontFamily: 'Space Mono,monospace' }}>
            {mock ? 'Trend unavailable in demo mode' : 'Collecting data…'}
          </div>
          <div style={{ fontSize: 11, color: 'var(--muted2)' }}>
            {mock
              ? 'Start the backend to record daily risk history.'
              : `${activeDays} day recorded so far — chart unlocks once at least 2 days of history exist.`}
          </div>
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={180}>
          <AreaChart data={series} margin={{ top: 4, right: 8, left: -24, bottom: 0 }}>
            <XAxis dataKey="label" tick={{ fill: '#64748b', fontSize: 10, fontFamily: 'Space Mono,monospace' }} axisLine={false} tickLine={false} />
            <YAxis allowDecimals={false} tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
            <Tooltip
              contentStyle={{ background: 'var(--surface2)', border: '1px solid var(--border2)', borderRadius: 8, fontSize: 11, color: 'var(--text)', fontFamily: 'Space Mono,monospace' }}
            />
            <Legend wrapperStyle={{ fontSize: 10, fontFamily: 'Space Mono,monospace' }} />
            <Area type="monotone" dataKey="high" name="HIGH" stackId="t" stroke={RISK_COLOR.high} fill={RISK_COLOR.high} fillOpacity={0.35} />
            <Area type="monotone" dataKey="medium" name="MEDIUM" stackId="t" stroke={RISK_COLOR.medium} fill={RISK_COLOR.medium} fillOpacity={0.3} />
            <Area type="monotone" dataKey="low" name="LOW" stackId="t" stroke={RISK_COLOR.low} fill={RISK_COLOR.low} fillOpacity={0.25} />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </div>
  )
}
