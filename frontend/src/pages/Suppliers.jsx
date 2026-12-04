import { useEffect, useState, useCallback } from 'react'
import {
  fetchExposure,
  createSupplier,
  deleteSupplier,
  importSuppliersCsv,
  loadDemoSuppliers,
  createRoute,
  deleteRoute,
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

export default function Suppliers() {
  const [exposure, setExposure] = useState(null)
  const [loading, setLoading] = useState(true)
  const [formError, setFormError] = useState('')
  const [csvText, setCsvText] = useState('')
  const [csvResult, setCsvResult] = useState(null)

  const [name, setName] = useState('')
  const [country, setCountry] = useState('')
  const [city, setCity] = useState('')
  const [category, setCategory] = useState('manufacturing')
  const [spendShare, setSpendShare] = useState('')

  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState('')
  const [viaPoints, setViaPoints] = useState('')
  const [routeError, setRouteError] = useState('')

  const refresh = useCallback(async () => {
    try {
      const data = await fetchExposure()
      setExposure(data)
    } catch {
      toast('Could not load supply chain exposure', 'error')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  const handleAddSupplier = async (e) => {
    e.preventDefault()
    setFormError('')
    const parsedShare = Number(spendShare)
    if (!name.trim() || !country.trim()) {
      setFormError('Supplier name and country are required.')
      return
    }
    if (!Number.isFinite(parsedShare) || parsedShare < 0 || parsedShare > 100) {
      setFormError('Spend share must be a number between 0 and 100.')
      return
    }
    try {
      await createSupplier({
        name: name.trim(),
        country: country.trim(),
        city: city.trim(),
        category: category.trim() || 'general',
        spend_share: parsedShare,
      })
      setName('')
      setCountry('')
      setCity('')
      setSpendShare('')
      toast('Supplier added ✓', 'success')
      await refresh()
    } catch (err) {
      setFormError(err.message)
    }
  }

  const handleDeleteSupplier = async (id) => {
    try {
      await deleteSupplier(id)
      toast('Supplier removed', 'info')
      await refresh()
    } catch (err) {
      toast(err.message, 'error')
    }
  }

  const handleCsvImport = async (e) => {
    e.preventDefault()
    if (!csvText.trim()) {
      setCsvResult({ imported: 0, skipped: 0, errors: ['Paste CSV rows before importing.'] })
      return
    }
    try {
      const res = await importSuppliersCsv(csvText)
      setCsvResult(res)
      if (res.imported > 0) {
        toast(`Imported ${res.imported} supplier(s) ✓`, 'success')
        await refresh()
      }
    } catch (err) {
      setCsvResult({ imported: 0, skipped: 0, errors: [err.message] })
    }
  }

  const handleLoadDemo = async () => {
    try {
      const res = await loadDemoSuppliers()
      setCsvResult(res)
      toast(`Loaded ${res.imported} demo supplier(s)`, 'success')
      await refresh()
    } catch (err) {
      toast(err.message, 'error')
    }
  }

  const handleAddRoute = async (e) => {
    e.preventDefault()
    setRouteError('')
    if (!origin.trim() || !destination.trim()) {
      setRouteError('Both origin and destination are required.')
      return
    }
    try {
      await createRoute({
        origin: origin.trim(),
        destination: destination.trim(),
        via_points: viaPoints.split(',').map(v => v.trim()).filter(Boolean),
      })
      setOrigin('')
      setDestination('')
      setViaPoints('')
      toast('Route added ✓', 'success')
      await refresh()
    } catch (err) {
      setRouteError(err.message)
    }
  }

  const handleDeleteRoute = async (id) => {
    try {
      await deleteRoute(id)
      toast('Route removed', 'info')
      await refresh()
    } catch (err) {
      toast(err.message, 'error')
    }
  }

  const suppliers = exposure?.suppliers ?? []
  const routes = exposure?.routes ?? []

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)', color: 'var(--text)', paddingTop: 76, paddingBottom: 48 }}>
      <main style={{ maxWidth: 1320, margin: '0 auto', padding: '0 1.5rem', display: 'flex', flexDirection: 'column', gap: 20 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
          <div>
            <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--blue)', letterSpacing: 2 }}>
              YOUR SUPPLY CHAIN
            </div>
            <h1 style={{ fontFamily: 'Syne,sans-serif', fontSize: 28, fontWeight: 800, margin: '4px 0 0' }}>
              Suppliers, Routes & Exposure
            </h1>
          </div>
          <button type="button" onClick={handleLoadDemo} style={btnPrimary}>
            Load 10-Supplier Demo
          </button>
        </div>

        {/* Exposure summary cards */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
          {[
            { label: 'High-Risk Exposure', value: `${exposure?.exposure_score ?? 0}%`, sub: 'of total spend', color: RISK_COLOR.high },
            { label: 'Total Spend Mapped', value: `${exposure?.total_spend_share ?? 0}%`, sub: `${suppliers.length} suppliers`, color: 'var(--blue)' },
            { label: 'Flagged Suppliers', value: `${exposure?.flagged_suppliers ?? 0}`, sub: 'in high-risk regions', color: RISK_COLOR.medium },
            { label: 'Flagged Routes', value: `${exposure?.flagged_routes ?? 0}`, sub: `${routes.length} routes tracked`, color: RISK_COLOR.high },
          ].map(s => (
            <div key={s.label} style={{ ...card, borderLeft: `3px solid ${s.color}` }}>
              <div style={{ fontSize: 11, color: s.color, fontWeight: 600 }}>{s.label}</div>
              <div style={{ fontSize: 32, fontWeight: 900, fontFamily: 'Space Mono,monospace', color: s.color, margin: '6px 0 2px' }}>
                {loading ? '—' : s.value}
              </div>
              <div style={{ fontSize: 11, color: 'var(--muted2)' }}>{s.sub}</div>
            </div>
          ))}
        </div>

        {/* Forms: Add Supplier + CSV Import */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          <form onSubmit={handleAddSupplier} style={card}>
            <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 12 }}>
              ADD SUPPLIER
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              <input aria-label="Supplier name" placeholder="Supplier name *" value={name} onChange={e => setName(e.target.value)} style={inputStyle} />
              <input aria-label="Supplier country" placeholder="Country (e.g. China) *" value={country} onChange={e => setCountry(e.target.value)} style={inputStyle} />
              <input aria-label="Supplier city" placeholder="City (optional)" value={city} onChange={e => setCity(e.target.value)} style={inputStyle} />
              <input aria-label="Supplier category" placeholder="Category (e.g. semiconductors)" value={category} onChange={e => setCategory(e.target.value)} style={inputStyle} />
              <input aria-label="Spend share" type="number" step="0.1" placeholder="Spend share % (0-100) *" value={spendShare} onChange={e => setSpendShare(e.target.value)} style={inputStyle} />
              <button type="submit" style={btnPrimary}>Add Supplier</button>
            </div>
            {formError && <div role="alert" style={{ marginTop: 10, fontSize: 12, color: RISK_COLOR.high }}>{formError}</div>}
          </form>

          <form onSubmit={handleCsvImport} style={card}>
            <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 12 }}>
              CSV BULK IMPORT (name,country,city,category,spend_share)
            </div>
            <textarea
              aria-label="Supplier CSV"
              rows={3}
              placeholder={'name,country,city,category,spend_share\nAcme Chips,Taiwan,Hsinchu,semiconductors,25'}
              value={csvText}
              onChange={e => setCsvText(e.target.value)}
              style={{ ...inputStyle, fontFamily: 'Space Mono,monospace', fontSize: 11, resize: 'vertical' }}
            />
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 10, gap: 10 }}>
              <input
                type="file"
                accept=".csv,text/csv"
                aria-label="Upload CSV file"
                onChange={async (e) => {
                  const file = e.target.files?.[0]
                  if (file) setCsvText(await file.text())
                }}
                style={{ fontSize: 11, color: 'var(--text2)' }}
              />
              <button type="submit" style={btnPrimary}>Import CSV</button>
            </div>
            {csvResult && (
              <div style={{ marginTop: 10, fontSize: 12 }}>
                <div style={{ color: 'var(--text)' }}>
                  Imported <strong>{csvResult.imported}</strong>, skipped <strong>{csvResult.skipped}</strong>
                </div>
                {csvResult.errors?.length > 0 && (
                  <ul role="alert" style={{ margin: '6px 0 0', paddingLeft: 18, color: RISK_COLOR.high, fontSize: 11 }}>
                    {csvResult.errors.map((err, i) => <li key={i}>{err}</li>)}
                  </ul>
                )}
              </div>
            )}
          </form>
        </div>

        {/* Suppliers Table */}
        <div style={card}>
          <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 12 }}>
            SUPPLIERS ({suppliers.length})
          </div>
          {suppliers.length === 0 ? (
            <div style={{ fontSize: 13, color: 'var(--muted2)', padding: '1rem 0' }}>
              No suppliers added yet. Add one above or click &ldquo;Load 10-Supplier Demo&rdquo;.
            </div>
          ) : (
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
                <thead>
                  <tr style={{ textAlign: 'left', color: 'var(--muted2)', borderBottom: '1px solid var(--border)' }}>
                    <th style={{ padding: '8px 6px' }}>Supplier</th>
                    <th style={{ padding: '8px 6px' }}>Region</th>
                    <th style={{ padding: '8px 6px' }}>Category</th>
                    <th style={{ padding: '8px 6px' }}>Spend</th>
                    <th style={{ padding: '8px 6px' }}>Risk</th>
                    <th style={{ padding: '8px 6px' }}>Suggested Lower-Risk Alternatives</th>
                    <th style={{ padding: '8px 6px' }} />
                  </tr>
                </thead>
                <tbody>
                  {suppliers.map(s => (
                    <tr key={s.id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '10px 6px', fontWeight: 600 }}>{s.name}</td>
                      <td style={{ padding: '10px 6px' }}>
                        {flagFor(s.country)} {s.city ? `${s.city}, ` : ''}{s.country}
                      </td>
                      <td style={{ padding: '10px 6px', textTransform: 'capitalize', color: 'var(--text2)' }}>{s.category}</td>
                      <td style={{ padding: '10px 6px', fontFamily: 'Space Mono,monospace' }}>{s.spend_share}%</td>
                      <td style={{ padding: '10px 6px' }}>
                        <span style={{ color: RISK_COLOR[s.risk], fontWeight: 700, fontFamily: 'Space Mono,monospace' }}>
                          {s.risk.toUpperCase()} ({s.matching_events})
                        </span>
                      </td>
                      <td style={{ padding: '10px 6px', fontSize: 11, color: 'var(--text2)' }}>
                        {s.alternatives?.length
                          ? s.alternatives.map(a => `${flagFor(a.country)} ${a.country} (${a.risk})`).join(', ')
                          : '—'}
                      </td>
                      <td style={{ padding: '10px 6px', textAlign: 'right' }}>
                        <button
                          type="button"
                          aria-label={`Delete ${s.name}`}
                          onClick={() => handleDeleteSupplier(s.id)}
                          style={{ background: 'transparent', border: '1px solid var(--border2)', color: RISK_COLOR.high, borderRadius: 6, padding: '4px 8px', cursor: 'pointer', fontSize: 11 }}
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Routes Form + Table */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.5fr', gap: 16 }}>
          <form onSubmit={handleAddRoute} style={card}>
            <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 12 }}>
              ADD SHIPPING ROUTE
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <input aria-label="Route origin" placeholder="Origin (e.g. Shanghai or China) *" value={origin} onChange={e => setOrigin(e.target.value)} style={inputStyle} />
              <input aria-label="Route destination" placeholder="Destination (e.g. Rotterdam or Germany) *" value={destination} onChange={e => setDestination(e.target.value)} style={inputStyle} />
              <input aria-label="Route via points" placeholder="Via chokepoints (comma-separated, e.g. Suez Canal)" value={viaPoints} onChange={e => setViaPoints(e.target.value)} style={inputStyle} />
              <button type="submit" style={btnPrimary}>Add Route</button>
              {routeError && <div role="alert" style={{ fontSize: 12, color: RISK_COLOR.high }}>{routeError}</div>}
            </div>
          </form>

          <div style={card}>
            <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 12 }}>
              MONITORED ROUTES ({routes.length})
            </div>
            {routes.length === 0 ? (
              <div style={{ fontSize: 13, color: 'var(--muted2)' }}>No shipping routes added yet.</div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {routes.map(r => (
                  <div key={r.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, padding: '10px 12px', borderRadius: 10, background: 'var(--surface2)', border: `1px solid ${RISK_COLOR[r.risk]}33` }}>
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600 }}>
                        {r.origin} → {r.destination}
                        {r.via_points.length > 0 && (
                          <span style={{ fontSize: 11, color: 'var(--text2)', fontWeight: 400 }}>
                            {' '}via {r.via_points.join(', ')}
                          </span>
                        )}
                      </div>
                      {r.flagged_via.length > 0 && (
                        <div style={{ fontSize: 11, color: RISK_COLOR.high, marginTop: 2 }}>
                          Chokepoint alert: {r.flagged_via.join(', ')}
                        </div>
                      )}
                      {r.top_event && <div style={{ fontSize: 11, color: 'var(--muted2)', marginTop: 2 }}>{r.top_event}</div>}
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', fontWeight: 700, color: RISK_COLOR[r.risk] }}>
                        {r.risk.toUpperCase()}
                      </span>
                      <button
                        type="button"
                        aria-label={`Delete route ${r.name}`}
                        onClick={() => handleDeleteRoute(r.id)}
                        style={{ background: 'transparent', border: '1px solid var(--border2)', color: RISK_COLOR.high, borderRadius: 6, padding: '4px 8px', cursor: 'pointer', fontSize: 11 }}
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </main>
      <ToastContainer />
    </div>
  )
}
