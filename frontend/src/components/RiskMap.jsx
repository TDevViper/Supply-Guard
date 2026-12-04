import { useEffect, useState } from 'react'
import { MapContainer, TileLayer, CircleMarker, Popup, useMap } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { RISK_COLOR, flagFor } from '../constants'

const TILES = {
  dark: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
  light: 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
}

function useTheme() {
  const read = () => document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark'
  const [theme, setTheme] = useState(read)
  useEffect(() => {
    const obs = new MutationObserver(() => setTheme(read()))
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => obs.disconnect()
  }, [])
  return theme
}

function MapFocusController({ focusedCountry, mapped }) {
  const map = useMap()
  useEffect(() => {
    if (!focusedCountry?.country) return
    const target = mapped.find(r => r.country === focusedCountry.country)
    if (target) {
      map.flyTo([target.lat, target.lng], 4, { duration: 0.6 })
    }
  }, [focusedCountry, mapped, map])
  return null
}

export default function RiskMap({
  risks,
  suppliers = [],
  selectedCountry = null,
  onSelectCountry = null,
  focusedCountry = null,
}) {
  const theme = useTheme()
  const mapped = risks.filter(r => r.lat != null && r.lng != null)
  const unmapped = risks.length - mapped.length
  const mappedSuppliers = suppliers.filter(s => s.lat != null && s.lng != null)
  const ordered = [...mapped].sort((a, b) => ['low', 'medium', 'high'].indexOf(a.risk) - ['low', 'medium', 'high'].indexOf(b.risk))

  return (
    <div style={{ position: 'relative', height: 340, isolation: 'isolate', borderRadius: '0 0 16px 16px', overflow: 'hidden' }}>
      <MapContainer center={[25, 15]} zoom={2} minZoom={2} maxZoom={6} worldCopyJump scrollWheelZoom={false}
        style={{ height: '100%', width: '100%', background: 'var(--bg2)' }}>
        <TileLayer key={theme} url={TILES[theme]} attribution='&copy; OpenStreetMap contributors &copy; CARTO' />
        <MapFocusController focusedCountry={focusedCountry} mapped={mapped} />
        {ordered.map(r => {
          const isSelected = selectedCountry === r.country
          return (
            <CircleMarker
              key={r.country}
              center={[r.lat, r.lng]}
              radius={8 + Math.min(14, Math.sqrt(r.total_events || 1) * 3)}
              eventHandlers={{
                click: () => onSelectCountry?.(r.country),
              }}
              pathOptions={{
                color: isSelected ? '#ffffff' : RISK_COLOR[r.risk],
                fillColor: RISK_COLOR[r.risk],
                fillOpacity: isSelected ? 0.75 : 0.45,
                weight: isSelected ? 3 : 2,
              }}
            >
              <Popup>
                <strong>{flagFor(r.country)} {r.country}</strong><br />
                <span style={{ color: RISK_COLOR[r.risk], fontWeight: 700 }}>{r.risk.toUpperCase()}</span>
                {r.category && <> · {r.category}</>}<br />
                {r.event}<br />
                <small>{r.total_events} event(s){r.counts ? ` — ${r.counts.high} high, ${r.counts.medium} medium, ${r.counts.low} low` : ''}</small>
              </Popup>
            </CircleMarker>
          )
        })}
        {mappedSuppliers.map((s, idx) => (
          <CircleMarker
            key={`sup-${s.id}`}
            center={[s.lat + (idx % 3) * 0.45, s.lng + (idx % 2) * 0.45]}
            radius={6}
            pathOptions={{ color: '#38bdf8', fillColor: RISK_COLOR[s.risk] || '#38bdf8', fillOpacity: 0.9, weight: 2 }}
          >
            <Popup>
              <strong>🏭 {s.name}</strong><br />
              {flagFor(s.country)} {s.city ? `${s.city}, ` : ''}{s.country}<br />
              <small>{s.spend_share}% spend · {s.category} · <span style={{ color: RISK_COLOR[s.risk], fontWeight: 700 }}>{s.risk.toUpperCase()}</span></small>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>

      <div style={{ position: 'absolute', left: 10, bottom: 10, zIndex: 500, display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap',
        background: 'var(--surface)', border: '1px solid var(--border2)', borderRadius: 8, padding: '5px 10px',
        fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--text2)' }}>
        {['high', 'medium', 'low'].map(k => (
          <span key={k} style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <span style={{ width: 8, height: 8, borderRadius: '50%', background: RISK_COLOR[k] }} />{k}
          </span>
        ))}
        {mappedSuppliers.length > 0 && (
          <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <span style={{ width: 8, height: 8, borderRadius: '50%', border: '2px solid #38bdf8' }} />supplier
          </span>
        )}
        {unmapped > 0 && <span style={{ color: 'var(--muted2)' }}>· {unmapped} unmapped</span>}
      </div>
    </div>
  )
}
