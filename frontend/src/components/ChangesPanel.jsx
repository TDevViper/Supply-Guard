import { RISK_COLOR, flagFor } from '../constants'

export default function ChangesPanel({ changes, mock }) {
  const regionChanges = changes?.region_changes ?? []
  const newHigh = changes?.new_high_events ?? []

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <span style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2 }}>
          🔔 WHAT CHANGED (24H)
        </span>
        {changes && (
          <span style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted2)' }}>
            {regionChanges.length} SHIFT{regionChanges.length === 1 ? '' : 'S'} · {newHigh.length} HIGH
          </span>
        )}
      </div>

      {mock || !changes ? (
        <div style={{ fontSize: 12, color: 'var(--muted2)', padding: '12px 0' }}>
          Change tracking requires live persistence.
        </div>
      ) : regionChanges.length === 0 && newHigh.length === 0 ? (
        <div style={{ fontSize: 12, color: 'var(--muted2)', padding: '12px 0' }}>
          No region risk shifts or new critical events in this window.
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 200, overflowY: 'auto' }}>
          {regionChanges.map((c) => {
            const up = c.direction === 'escalated'
            const color = up ? RISK_COLOR.high : RISK_COLOR.low
            return (
              <div
                key={c.country}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 10,
                  padding: '8px 12px',
                  borderRadius: 10,
                  background: 'var(--surface2)',
                  border: `1px solid ${color}33`,
                }}
              >
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text)' }}>
                    {flagFor(c.country)} {c.country}
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--text2)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {c.event}
                  </div>
                </div>
                <span style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', fontWeight: 700, color, flexShrink: 0 }}>
                  {up ? '▲' : '▼'} {c.from_risk.toUpperCase()} → {c.to_risk.toUpperCase()}
                </span>
              </div>
            )
          })}

          {newHigh.slice(0, 4).map((ev) => (
            <div
              key={ev.id}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                padding: '7px 12px',
                borderRadius: 10,
                background: 'rgba(239,68,68,0.06)',
                border: '1px solid rgba(239,68,68,0.18)',
                fontSize: 11,
              }}
            >
              <span style={{ fontSize: 9, fontFamily: 'Space Mono,monospace', fontWeight: 700, color: RISK_COLOR.high, flexShrink: 0 }}>
                NEW HIGH
              </span>
              <span style={{ color: 'var(--text)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {flagFor(ev.country)} {ev.country}: {ev.title}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
