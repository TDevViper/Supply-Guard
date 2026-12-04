const BASE = '/api'

// Used ONLY when the backend is unreachable. The UI is told (mock: true) so it can say so.
export const MOCK_NEWS = [
  { id: 1, title: 'Major flood disrupts Yangtze River ports in China', country: 'China', risk: 'high', category: 'weather', time: 'demo', method: 'mock' },
  { id: 2, title: 'Dock workers strike at Rotterdam port', country: 'Netherlands', risk: 'high', category: 'transport', time: 'demo', method: 'mock' },
  { id: 3, title: 'Taiwan Strait tensions rise amid military drills', country: 'Taiwan', risk: 'high', category: 'war', time: 'demo', method: 'mock' },
  { id: 4, title: 'Monsoon delays affect India logistics networks', country: 'India', risk: 'medium', category: 'weather', time: 'demo', method: 'mock' },
  { id: 5, title: 'Ukraine grain export corridor partially restored', country: 'Ukraine', risk: 'medium', category: 'war', time: 'demo', method: 'mock' },
  { id: 6, title: 'US-Mexico border delays ease after negotiations', country: 'United States', risk: 'low', category: 'politics', time: 'demo', method: 'mock' },
]

export const MOCK_RISK = [
  { country: 'China', risk: 'high', category: 'weather', event: 'Flood + port disruption', lat: 35.86, lng: 104.19, total_events: 1, counts: { high: 1, medium: 0, low: 0 }, score: 100 },
  { country: 'Netherlands', risk: 'high', category: 'transport', event: 'Dock worker strike', lat: 52.13, lng: 5.29, total_events: 1, counts: { high: 1, medium: 0, low: 0 }, score: 100 },
  { country: 'Taiwan', risk: 'high', category: 'war', event: 'Military tensions', lat: 23.69, lng: 120.96, total_events: 1, counts: { high: 1, medium: 0, low: 0 }, score: 100 },
  { country: 'India', risk: 'medium', category: 'weather', event: 'Monsoon delays', lat: 20.59, lng: 78.96, total_events: 1, counts: { high: 0, medium: 1, low: 0 }, score: 67 },
  { country: 'Ukraine', risk: 'medium', category: 'war', event: 'Grain corridor partially restored', lat: 48.37, lng: 31.16, total_events: 1, counts: { high: 0, medium: 1, low: 0 }, score: 67 },
  { country: 'United States', risk: 'low', category: 'politics', event: 'Border delay easing', lat: 37.09, lng: -95.71, total_events: 1, counts: { high: 0, medium: 0, low: 1 }, score: 33 },
]

async function getJSON(path) {
  const res = await fetch(`${BASE}${path}`)
  if (!res.ok) throw new Error(`${path} -> HTTP ${res.status}`)
  return res.json()
}

/** Fetch feed, country risks, trend, changes, and exposure together. `mock` is true when backend is unreachable. */
export async function fetchDashboard() {
  try {
    const [news, risks] = await Promise.all([getJSON('/news'), getJSON('/risk')])
    const [trendRes, changesRes, exposureRes] = await Promise.allSettled([
      getJSON('/trend?days=7'),
      getJSON('/changes'),
      getJSON('/exposure'),
    ])
    return {
      news,
      risks,
      trend: trendRes.status === 'fulfilled' ? trendRes.value : null,
      changes: changesRes.status === 'fulfilled' ? changesRes.value : null,
      exposure: exposureRes.status === 'fulfilled' ? exposureRes.value : null,
      mock: false,
    }
  } catch (err) {
    console.warn('Backend unavailable, showing demo data:', err)
    return { news: MOCK_NEWS, risks: MOCK_RISK, trend: null, changes: null, exposure: null, mock: true }
  }
}

export async function fetchTrend(days = 7) {
  try { return await getJSON(`/trend?days=${days}`) } catch { return null }
}

export async function fetchChanges(since) {
  try {
    const qs = since ? `?since=${encodeURIComponent(since)}` : ''
    return await getJSON(`/changes${qs}`)
  } catch {
    return null
  }
}

export async function fetchStatus() {
  try { return await getJSON('/status') } catch { return null }
}

/** Throws on failure so the chat can show a real error. */
export async function sendChat(message, history) {
  const res = await fetch(`${BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, history }),
  })
  if (!res.ok) throw new Error(`chat -> HTTP ${res.status}`)
  return res.json() // { reply, method }
}

/** Submit a classification correction for future labelling. */
export async function submitFeedback(payload) {
  const res = await fetch(`${BASE}/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) throw new Error(`feedback -> HTTP ${res.status}`)
  return res.json()
}

async function mutateJSON(path, method, body) {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) {
    let detail = `${path} -> HTTP ${res.status}`
    try {
      const err = await res.json()
      if (err?.detail) detail = err.detail
    } catch { /* keep HTTP status fallback */ }
    throw new Error(detail)
  }
  if (res.status === 204) return null
  return res.json()
}

export const fetchExposure = () => getJSON('/exposure')
export const createSupplier = (payload) => mutateJSON('/suppliers', 'POST', payload)
export const deleteSupplier = (id) => mutateJSON(`/suppliers/${id}`, 'DELETE')
export const importSuppliersCsv = (csvText) => mutateJSON('/suppliers/import', 'POST', { csv_text: csvText })
export const loadDemoSuppliers = () => mutateJSON('/suppliers/demo', 'POST')
export const createRoute = (payload) => mutateJSON('/routes', 'POST', payload)
export const deleteRoute = (id) => mutateJSON(`/routes/${id}`, 'DELETE')

export const fetchAlertRules = () => getJSON('/alerts/rules')
export const createAlertRule = (payload) => mutateJSON('/alerts/rules', 'POST', payload)
export const toggleAlertRule = (id, enabled) => mutateJSON(`/alerts/rules/${id}`, 'PATCH', { enabled })
export const deleteAlertRule = (id) => mutateJSON(`/alerts/rules/${id}`, 'DELETE')
export const fetchAlertHistory = () => getJSON('/alerts/history')
export const evaluateAlerts = () => mutateJSON('/alerts/evaluate', 'POST')
export const flushAlertDigest = () => mutateJSON('/alerts/digest', 'POST')
