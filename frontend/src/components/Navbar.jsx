import { Link, useLocation } from 'react-router-dom'
import { useState, useEffect } from 'react'

export default function Navbar() {
  const { pathname } = useLocation()
  const [dark, setDark] = useState(() => document.documentElement.getAttribute('data-theme') !== 'light')
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light')
    try { localStorage.setItem('sg-theme', dark ? 'dark' : 'light') } catch { /* private mode */ }
  }, [dark])
  return (
    <nav
      aria-label="Primary navigation"
      style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '0 1rem', height: 56, gap: 8,
        background: 'var(--nav-bg)', borderBottom: '1px solid var(--border)',
        backdropFilter: 'blur(20px)', position: 'fixed', top: 0, left: 0, right: 0, zIndex: 100,
      }}
    >
      <Link to="/" style={{ display: 'flex', alignItems: 'center', gap: 8, textDecoration: 'none', flexShrink: 0 }}>
        <div aria-hidden="true" style={{ width: 28, height: 28, borderRadius: 8, background: 'linear-gradient(135deg,#3b7ef8,#06b6d4)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 14, boxShadow: '0 0 20px rgba(59,126,248,0.4)' }}>⚡</div>
        <span style={{ fontFamily: 'Syne,sans-serif', fontWeight: 800, fontSize: 16, color: 'var(--text)', letterSpacing: -0.5 }}>
          Supply<span style={{ color: 'var(--blue)' }}>Guard</span>
        </span>
      </Link>
      <div style={{ display: 'flex', gap: 2, overflowX: 'auto', minWidth: 0 }}>
        {[['/', 'Home'], ['/dashboard', 'Dashboard'], ['/suppliers', 'Suppliers'], ['/alerts', 'Alerts']].map(([to, label]) => (
          <Link
            key={to}
            to={to}
            aria-current={pathname === to ? 'page' : undefined}
            style={{
              padding: '6px 10px', borderRadius: 8, fontSize: 12, fontWeight: 600,
              color: pathname === to ? 'var(--text)' : 'var(--muted2)',
              background: pathname === to ? 'rgba(59,126,248,0.15)' : 'transparent',
              border: pathname === to ? '1px solid rgba(59,126,248,0.3)' : '1px solid transparent',
              transition: 'all 0.2s', textDecoration: 'none', whiteSpace: 'nowrap',
            }}
          >
            {label}
          </Link>
        ))}
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0 }}>
        <button
          type="button"
          aria-label={dark ? 'Switch to light theme' : 'Switch to dark theme'}
          onClick={() => setDark(d => !d)}
          style={{
            background: 'var(--surface)', border: '1px solid var(--border2)', borderRadius: 20,
            padding: '5px 10px', cursor: 'pointer', fontSize: 12, color: 'var(--text2)',
            display: 'flex', alignItems: 'center', gap: 4, transition: 'all 0.2s',
          }}
        >
          {dark ? '☀️' : '🌙'}
        </button>
      </div>
    </nav>
  )
}
