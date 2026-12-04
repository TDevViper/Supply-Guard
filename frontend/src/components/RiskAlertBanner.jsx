/** In-flow banner (was position:fixed and covered the search bar). */
export default function RiskAlertBanner({ countries, onClose }) {
  if (!countries || countries.length === 0) return null
  const shown = countries.slice(0, 4).join(', ')
  const more = countries.length > 4 ? ` +${countries.length - 4} more` : ''
  return (
    <div role="alert" style={{ gridColumn: '1 / -1', background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.3)', borderRadius: 12, padding: '10px 16px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, minWidth: 0 }}>
        <div style={{ position: 'relative', display: 'flex', alignItems: 'center', justifyContent: 'center', width: 20, height: 20, flexShrink: 0 }}>
          <span style={{ position: 'absolute', width: 20, height: 20, borderRadius: '50%', background: '#ef4444', opacity: 0.3, animation: 'ping 1.5s ease-out infinite' }} />
          <span style={{ width: 8, height: 8, borderRadius: '50%', background: '#ef4444', boxShadow: '0 0 10px #ef4444' }} />
        </div>
        <span style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', fontWeight: 700, color: '#ef4444', letterSpacing: 1, background: 'rgba(239,68,68,0.15)', padding: '2px 8px', borderRadius: 4, border: '1px solid rgba(239,68,68,0.3)', flexShrink: 0 }}>CRITICAL ALERT</span>
        <span style={{ fontSize: 13, color: 'var(--text)', fontWeight: 500 }}>
          {countries.length} region{countries.length > 1 ? 's' : ''} at high risk: <strong>{shown}</strong>{more}
        </span>
      </div>
      <button onClick={onClose} aria-label="Dismiss alert" style={{ background: 'none', border: 'none', color: 'var(--muted2)', cursor: 'pointer', fontSize: 20, lineHeight: 1, padding: '0 4px' }}>×</button>
    </div>
  )
}
