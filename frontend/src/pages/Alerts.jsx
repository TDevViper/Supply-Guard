import { useEffect, useState, useCallback } from 'react'
import {
  fetchAlertRules,
  createAlertRule,
  toggleAlertRule,
  deleteAlertRule,
  fetchAlertHistory,
  evaluateAlerts,
  flushAlertDigest,
  fetchExposure,
} from '../services/api'
import { RISK_COLOR, flagFor } from '../constants'
import ToastContainer, { toast } from '../components/Toast'

const card = {
  background: 'var(--surface)',
  border: '1px solid var(--border)',
  borderRadius: 16,
  padding: '18px 20px',
}

const inputStyle = {
  background: 'var(--surface2)',
  border: '1px solid var(--border2)',
  borderRadius: 8,
  padding: '8px 12px',
  fontSize: 13,
  color: 'var(--text)',
  outline: 'none',
  fontFamily: 'Inter, sans-serif',
  width: '100%',
}

const btnPrimary = {
  padding: '8px 16px',
  borderRadius: 8,
  border: 'none',
  background: 'linear-gradient(135deg,#3b7ef8,#06b6d4)',
  color: '#fff',
  fontSize: 12,
  fontWeight: 700,
  cursor: 'pointer',
}

export default function Alerts() {
  const [rules, setRules] = useState([])
  const [history, setHistory] = useState([])
  const [suppliers, setSuppliers] = useState([])
  const [error, setError] = useState('')

  const [name, setName] = useState('')
  const [region, setRegion] = useState('')
  const [supplierId, setSupplierId] = useState('')
  const [minRisk, setMinRisk] = useState('high')
  const [category, setCategory] = useState('')
  const [channel, setChannel] = useState('in_app')
  const [cooldown, setCooldown] = useState('60')
  const [digestMode, setDigestMode] = useState(false)

  const refresh = useCallback(async () => {
    try {
      const [r, h, exp] = await Promise.all([
        fetchAlertRules(),
        fetchAlertHistory(),
        fetchExposure().catch(() => ({ suppliers: [] })),
      ])
      setRules(r)
      setHistory(h)
      setSuppliers(exp?.suppliers ?? [])
    } catch {
      toast('Failed to load alerts', 'error')
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  const handleCreate = async (e) => {
    e.preventDefault()
    setError('')
    if (!name.trim()) {
      setError('Rule name is required.')
      return
    }
    try {
      await createAlertRule({
        name: name.trim(),
        region: supplierId ? null : (region.trim() || null),
        supplier_id: supplierId ? Number(supplierId) : null,
        min_risk: minRisk,
        category: category || null,
        channel,
        cooldown_minutes: Number(cooldown) || 0,
        digest_mode: digestMode,
      })
      setName('')
      setRegion('')
      setSupplierId('')
      toast('Alert rule created ✓', 'success')
      await refresh()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleToggle = async (rule) => {
    await toggleAlertRule(rule.id, !rule.enabled)
    await refresh()
  }

  const handleDelete = async (id) => {
    await deleteAlertRule(id)
    toast('Rule deleted', 'info')
    await refresh()
  }

  const handleEvaluate = async () => {
    const res = await evaluateAlerts()
    toast(`Evaluated ${res.evaluated} new event(s) — ${res.triggered} triggered`, 'info')
    await refresh()
  }

  const handleDigest = async () => {
    const res = await flushAlertDigest()
    toast(`Processed ${res.processed} queued digest alert(s)`, 'success')
    await refresh()
  }

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)', color: 'var(--text)', paddingTop: 76, paddingBottom: 48 }}>
      <main style={{ maxWidth: 1320, margin: '0 auto', padding: '0 1.5rem', display: 'flex', flexDirection: 'column', gap: 20 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
          <div>
            <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--blue)', letterSpacing: 2 }}>
              WATCHLISTS & NOTIFICATIONS
            </div>
            <h1 style={{ fontFamily: 'Syne,sans-serif', fontSize: 28, fontWeight: 800, margin: '4px 0 0' }}>
              Alert Rules & History
            </h1>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" onClick={handleEvaluate} style={btnPrimary}>Run Check Now</button>
            <button type="button" onClick={handleDigest} style={{ ...btnPrimary, background: 'var(--surface2)', color: 'var(--blue)', border: '1px solid var(--border2)' }}>
              Send Daily Digest
            </button>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.4fr', gap: 16 }}>
          <form onSubmit={handleCreate} style={card}>
            <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 12 }}>
              CREATE ALERT RULE
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <input aria-label="Rule name" placeholder="Rule name (e.g. Taiwan Fab Watch) *" value={name} onChange={e => setName(e.target.value)} style={inputStyle} />
              <select aria-label="Watch supplier" value={supplierId} onChange={e => setSupplierId(e.target.value)} style={inputStyle}>
                <option value="">Any supplier / filter by region below</option>
                {suppliers.map(s => (
                  <option key={s.id} value={s.id}>{s.name} ({s.country})</option>
                ))}
              </select>
              {!supplierId && (
                <input aria-label="Watch region" placeholder="Region (optional, e.g. China or Taiwan)" value={region} onChange={e => setRegion(e.target.value)} style={inputStyle} />
              )}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <select aria-label="Minimum risk" value={minRisk} onChange={e => setMinRisk(e.target.value)} style={inputStyle}>
                  <option value="high">Min risk: high</option>
                  <option value="medium">Min risk: medium</option>
                  <option value="low">Min risk: low</option>
                </select>
                <select aria-label="Category filter" value={category} onChange={e => setCategory(e.target.value)} style={inputStyle}>
                  <option value="">All categories</option>
                  <option value="weather">weather</option>
                  <option value="war">war</option>
                  <option value="transport">transport</option>
                  <option value="politics">politics</option>
                </select>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <select aria-label="Delivery channel" value={channel} onChange={e => setChannel(e.target.value)} style={inputStyle}>
                  <option value="in_app">In-app log</option>
                  <option value="webhook">Slack / Webhook (.env)</option>
                  <option value="email">Email SMTP (.env)</option>
                </select>
                <input aria-label="Cooldown minutes" type="number" min="0" placeholder="Cooldown (min)" value={cooldown} onChange={e => setCooldown(e.target.value)} style={inputStyle} />
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, color: 'var(--text2)', cursor: 'pointer' }}>
                <input type="checkbox" checked={digestMode} onChange={e => setDigestMode(e.target.checked)} />
                Queue as daily digest instead of immediate delivery
              </label>
              <button type="submit" style={btnPrimary}>Create Rule</button>
              {error && <div role="alert" style={{ fontSize: 12, color: RISK_COLOR.high }}>{error}</div>}
            </div>
          </form>

          <div style={card}>
            <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 12 }}>
              ACTIVE WATCHLIST RULES ({rules.length})
            </div>
            {rules.length === 0 ? (
              <div style={{ fontSize: 13, color: 'var(--muted2)' }}>No alert rules configured yet.</div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {rules.map(r => (
                  <div key={r.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, padding: '10px 12px', borderRadius: 10, background: 'var(--surface2)', border: '1px solid var(--border)' }}>
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600 }}>
                        {r.name} {!r.enabled && <span style={{ color: 'var(--muted2)', fontSize: 11 }}>(paused)</span>}
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--text2)', fontFamily: 'Space Mono,monospace' }}>
                        {r.supplier_name ? `Supplier: ${r.supplier_name}` : (r.region ? `Region: ${r.region}` : 'All regions')} · ≥{r.min_risk.toUpperCase()}
                        {r.category ? ` · ${r.category}` : ''} · {r.channel} · {r.digest_mode ? 'digest' : `${r.cooldown_minutes}m cooldown`}
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: 6 }}>
                      <button type="button" onClick={() => handleToggle(r)} style={{ background: 'transparent', border: '1px solid var(--border2)', color: 'var(--text2)', borderRadius: 6, padding: '4px 8px', cursor: 'pointer', fontSize: 11 }}>
                        {r.enabled ? 'Pause' : 'Enable'}
                      </button>
                      <button type="button" onClick={() => handleDelete(r.id)} style={{ background: 'transparent', border: '1px solid var(--border2)', color: RISK_COLOR.high, borderRadius: 6, padding: '4px 8px', cursor: 'pointer', fontSize: 11 }}>
                        Delete
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div style={card}>
          <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 12 }}>
            ALERT HISTORY ({history.length})
          </div>
          {history.length === 0 ? (
            <div style={{ fontSize: 13, color: 'var(--muted2)' }}>No alerts triggered yet.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {history.map(h => (
                <div key={h.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, padding: '10px 12px', borderRadius: 10, background: 'var(--surface2)', borderLeft: `3px solid ${RISK_COLOR[h.risk] || 'var(--blue)'}` }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 12, fontWeight: 600 }}>
                      {flagFor(h.country)} {h.country} · {h.rule_name}
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--text2)' }}>{h.title}</div>
                    {h.error && <div style={{ fontSize: 11, color: RISK_COLOR.high }}>{h.error}</div>}
                  </div>
                  <div style={{ textAlign: 'right', flexShrink: 0, fontSize: 10, fontFamily: 'Space Mono,monospace' }}>
                    <div style={{ color: h.status === 'failed' ? RISK_COLOR.high : 'var(--green)', fontWeight: 700 }}>
                      {h.status.toUpperCase()} ({h.channel})
                    </div>
                    <div style={{ color: 'var(--muted2)' }}>{h.created_at}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </main>
      <ToastContainer />
    </div>
  )
}
