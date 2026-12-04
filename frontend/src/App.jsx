import { useState, useEffect, useMemo, useCallback, useRef, Suspense, lazy } from 'react';
import { Link } from 'react-router-dom';
import CountUp from 'react-countup';
import RiskAlertBanner from './components/RiskAlertBanner';
import DashboardHeader from './components/DashboardHeader';
import AlertCard from './components/AlertCard';
import Skeleton from './components/Skeleton';
import ToastContainer, { toast } from './components/Toast';
import { fetchDashboard } from './services/api';
import { RISK_COLOR, RISK_SCORE_FALLBACK, buildCategoryData, flagFor } from './constants';

const RiskMap = lazy(() => import('./components/RiskMap'));
const RegionRiskChart = lazy(() => import('./components/RegionRiskChart'));
const CategoryChart = lazy(() => import('./components/CategoryChart'));
const TrendChart = lazy(() => import('./components/TrendChart'));
const ChangesPanel = lazy(() => import('./components/ChangesPanel'));
const AIChat = lazy(() => import('./components/AIChat'));

const WidgetFallback = ({ height = 180 }) => (
  <div style={{ height, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--muted2)', fontSize: 11, fontFamily: 'Space Mono,monospace' }}>
    Loading module…
  </div>
);

function AISummary({ news, mock }) {
  const high = news.filter(n => n.risk === 'high');
  const bycat = news.reduce((a, n) => { a[n.category] = (a[n.category] || 0) + 1; return a; }, {});
  const topcat = Object.entries(bycat).sort((a, b) => b[1] - a[1])[0]?.[0];
  const countries = [...new Set(high.map(n => n.country))].slice(0, 3);
  const byAI = news.filter(n => n.method === 'ollama').length;

  let provenance;
  if (mock) provenance = '⚠️ Backend unreachable — showing demo data';
  else if (news.length > 0 && byAI === news.length) provenance = `🔒 All ${news.length} headlines classified by a local AI model — no cloud data shared`;
  else if (byAI > 0) provenance = `🔒 ${byAI} of ${news.length} headlines classified by local AI, the rest by rule-based fallback`;
  else provenance = `ℹ️ ${news.length} headlines classified by rule-based fallback — start Ollama for AI classification`;

  return (
    <div style={{ background: 'var(--surface)', border: '1px solid rgba(59,126,248,0.2)', borderRadius: 14, padding: '16px 20px', display: 'flex', gap: 16, alignItems: 'flex-start', boxShadow: '0 0 40px rgba(59,126,248,0.06)' }}>
      <div aria-hidden="true" style={{ minWidth: 38, height: 38, borderRadius: 10, background: 'linear-gradient(135deg,#3b7ef8,#06b6d4)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 18, boxShadow: '0 4px 16px rgba(59,126,248,0.3)', flexShrink: 0 }}>🤖</div>
      <div>
        <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--blue)', letterSpacing: 2, marginBottom: 8 }}>AI BRIEFING</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          {high.length > 0
            ? <div style={{ fontSize: 13, color: 'var(--text)', fontWeight: 500 }}>⚠️ <strong>{high.length} critical events</strong> active — highest risk in {countries.join(', ')}</div>
            : <div style={{ fontSize: 13, color: 'var(--text)', fontWeight: 500 }}>✅ No critical events in the current feed</div>}
          {topcat && <div style={{ fontSize: 13, color: 'var(--text2)' }}>📦 Dominant disruption: <strong style={{ color: 'var(--text)' }}>{topcat}</strong></div>}
          <div style={{ fontSize: 12, color: 'var(--muted2)' }}>{provenance}</div>
        </div>
      </div>
    </div>
  );
}

const FILTERS = ['all', 'high', 'medium', 'low'];

const App = () => {
  const [headlines, setHeadlines] = useState([]);
  const [risks, setRisks] = useState([]);
  const [trend, setTrend] = useState(null);
  const [changes, setChanges] = useState(null);
  const [exposure, setExposure] = useState(null);
  const [mock, setMock] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [riskFilter, setRiskFilter] = useState('all');
  const [selectedCountry, setSelectedCountry] = useState(null);
  const [focusedCountry, setFocusedCountry] = useState(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [dismissedKey, setDismissedKey] = useState('');
  const [flash, setFlash] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);
  const inFlight = useRef(false);

  const loadData = useCallback(async (manual = false) => {
    if (inFlight.current) return;
    inFlight.current = true;
    setRefreshing(true);
    try {
      const { news, risks: riskData, trend: trendData, changes: changesData, exposure: exposureData, mock: isMock } = await fetchDashboard();
      setHeadlines(news); setRisks(riskData); setTrend(trendData); setChanges(changesData); setExposure(exposureData); setMock(isMock);
      setLastUpdated(new Date());
      setFlash(true); setTimeout(() => setFlash(false), 800);
      if (manual) toast(isMock ? 'Backend unreachable — showing demo data' : 'Intelligence updated ✓', isMock ? 'warning' : 'success');
    } catch (e) {
      console.error(e); toast('Failed to fetch data', 'error');
    } finally {
      inFlight.current = false; setRefreshing(false); setLoading(false);
    }
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  // Live updates via Server-Sent Events instead of 30-second polling.
  useEffect(() => {
    if (typeof EventSource === 'undefined') return undefined;
    const es = new EventSource('/api/stream');
    es.addEventListener('update', () => {
      loadData(false);
    });
    return () => es.close();
  }, [loadData]);

  useEffect(() => {
    const handler = (e) => {
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.metaKey || e.ctrlKey) return;
      if (e.key === 'r' || e.key === 'R') { loadData(true); }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [loadData]);

  const highCountries = useMemo(() => risks.filter(r => r.risk === 'high').map(r => r.country), [risks]);
  const alertKey = [...highCountries].sort().join('|');
  const showAlert = alertKey !== '' && alertKey !== dismissedKey;

  const filteredHeadlines = useMemo(() => {
    const q = searchTerm.toLowerCase();
    return headlines.filter(h =>
      (riskFilter === 'all' || h.risk === riskFilter) &&
      (!selectedCountry || h.country === selectedCountry) &&
      (h.title.toLowerCase().includes(q) || (h.country || '').toLowerCase().includes(q)));
  }, [searchTerm, riskFilter, selectedCountry, headlines]);

  const categoryData = useMemo(() => buildCategoryData(headlines), [headlines]);
  const chartData = useMemo(() => [...risks]
    .map(r => ({ name: `${flagFor(r.country)} ${r.country}`, score: r.score ?? RISK_SCORE_FALLBACK[r.risk], rawRisk: r.risk, events: r.total_events ?? 1 }))
    .sort((a, b) => b.score - a.score), [risks]);
  const stats = { high: risks.filter(r => r.risk === 'high').length, medium: risks.filter(r => r.risk === 'medium').length, low: risks.filter(r => r.risk === 'low').length };

  if (loading) return <Skeleton />;

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)', color: 'var(--text)', outline: flash ? '1.5px solid rgba(59,126,248,0.4)' : '1.5px solid transparent', transition: 'outline 0.4s ease' }}>
      <DashboardHeader onSearch={setSearchTerm} onRefresh={() => loadData(true)} refreshing={refreshing} />
      <main className="sg-dashboard-grid">
        {showAlert && <RiskAlertBanner countries={highCountries} onClose={() => setDismissedKey(alertKey)} />}

        <div style={{ display: 'flex', flexDirection: 'column', gap: 10, minWidth: 0 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
            <span style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2 }}>
              {mock ? 'DEMO FEED' : 'LIVE INTEL FEED'}
            </span>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <button
                type="button"
                className="sg-filter-toggle"
                aria-expanded={filtersOpen}
                aria-controls="feed-filters"
                onClick={() => setFiltersOpen(v => !v)}
                style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', padding: '3px 8px', borderRadius: 16, border: '1px solid var(--border2)', background: 'var(--surface)', color: 'var(--text2)', cursor: 'pointer' }}
              >
                Filters {filtersOpen ? '▲' : '▼'}
              </button>
              <span style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted2)', background: 'var(--surface)', padding: '3px 10px', borderRadius: 20, border: '1px solid var(--border)' }}>{filteredHeadlines.length} EVENTS</span>
            </div>
          </div>

          <div id="feed-filters" className={`sg-filters-bar${filtersOpen ? '' : ' is-collapsed'}`}>
            {FILTERS.map(f => (
              <button
                key={f}
                type="button"
                aria-pressed={riskFilter === f}
                onClick={() => setRiskFilter(f)}
                style={{
                  fontSize: 10, fontFamily: 'Space Mono,monospace', letterSpacing: 1, textTransform: 'uppercase', cursor: 'pointer',
                  padding: '4px 10px', borderRadius: 20, background: riskFilter === f ? 'rgba(59,126,248,0.15)' : 'transparent',
                  border: `1px solid ${riskFilter === f ? 'rgba(59,126,248,0.4)' : 'var(--border)'}`,
                  color: riskFilter === f ? 'var(--blue)' : 'var(--muted2)',
                }}
              >
                {f}
              </button>
            ))}
            {selectedCountry && (
              <button
                type="button"
                aria-label={`Clear region filter ${selectedCountry}`}
                onClick={() => setSelectedCountry(null)}
                style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', padding: '4px 10px', borderRadius: 20, background: 'rgba(59,126,248,0.15)', border: '1px solid var(--blue)', color: 'var(--blue)', cursor: 'pointer' }}
              >
                {flagFor(selectedCountry)} {selectedCountry} ×
              </button>
            )}
            {lastUpdated && <span style={{ marginLeft: 'auto', fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)' }}>updated {lastUpdated.toLocaleTimeString()}</span>}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, overflowY: 'auto', maxHeight: 'calc(100vh - 170px)' }}>
            {filteredHeadlines.length === 0
              ? <div style={{ textAlign: 'center', color: 'var(--muted)', fontSize: 11, fontFamily: 'Space Mono,monospace', padding: '3rem', letterSpacing: 2 }}>NO EVENTS FOUND</div>
              : filteredHeadlines.map(item => (
                <AlertCard
                  key={item.id}
                  item={item}
                  onLocateCountry={country => setFocusedCountry({ country, ts: Date.now() })}
                />
              ))}
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, minWidth: 0 }}>
          <AISummary news={headlines} mock={mock} />
          <div className="sg-stats-3">
            {[
              { key: 'high', label: 'Critical Regions', value: stats.high, color: RISK_COLOR.high, icon: '🔴', upBad: true },
              { key: 'medium', label: 'Elevated Risk', value: stats.medium, color: RISK_COLOR.medium, icon: '🟡', upBad: true },
              { key: 'low', label: 'Stable', value: stats.low, color: RISK_COLOR.low, icon: '🟢', upBad: false },
            ].map(s => {
              const delta = trend?.region_deltas?.[s.key];
              const deltaColor = delta == null || delta === 0 ? 'var(--muted2)' : (delta > 0) === s.upBad ? RISK_COLOR.high : RISK_COLOR.low;
              return (
                <div key={s.label} style={{ background: 'var(--surface)', borderRadius: 14, padding: '16px 20px', border: `1px solid ${s.color}22`, borderLeft: `3px solid ${s.color}` }}>
                  <div style={{ fontSize: 11, color: s.color, fontWeight: 600, marginBottom: 8 }}>{s.icon} {s.label}</div>
                  <div style={{ display: 'flex', alignItems: 'baseline', gap: 10 }}>
                    <div style={{ fontSize: 40, fontWeight: 900, color: s.color, lineHeight: 1, fontFamily: 'Space Mono,monospace' }}><CountUp end={s.value} duration={1.2} preserveValue /></div>
                    {delta != null && (
                      <span style={{ fontSize: 11, fontFamily: 'Space Mono,monospace', fontWeight: 700, color: deltaColor }}>
                        {delta > 0 ? `▲ +${delta}` : delta < 0 ? `▼ ${delta}` : '• 0'} vs yest.
                      </span>
                    )}
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--muted2)', marginTop: 4 }}>regions</div>
                </div>
              );
            })}
          </div>
          <div className="sg-split-2">
            <div style={{ background: 'var(--surface)', borderRadius: 16, border: '1px solid var(--border)', overflow: 'hidden', minWidth: 0 }}>
              <div style={{ padding: '14px 16px 8px', fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2 }}>
                🌍 GLOBAL RISK MAP {selectedCountry ? `· FILTERED: ${selectedCountry.toUpperCase()}` : ''}
              </div>
              <Suspense fallback={<WidgetFallback height={340} />}>
                <RiskMap
                  risks={risks}
                  suppliers={exposure?.suppliers || []}
                  selectedCountry={selectedCountry}
                  onSelectCountry={c => setSelectedCountry(prev => prev === c ? null : c)}
                  focusedCountry={focusedCountry}
                />
              </Suspense>
            </div>
            <div style={{ background: 'var(--surface)', borderRadius: 16, border: '1px solid var(--border)', padding: 16, minWidth: 0 }}>
              <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 12 }}>📊 RISK SCORE BY REGION</div>
              <Suspense fallback={<WidgetFallback height={280} />}>
                <RegionRiskChart data={chartData} />
              </Suspense>
            </div>
          </div>
          <div className="sg-grid-2">
            <div style={{ background: 'var(--surface)', borderRadius: 16, border: '1px solid var(--border)', padding: '16px 20px', minWidth: 0 }}>
              <Suspense fallback={<WidgetFallback />}>
                <TrendChart trend={trend} mock={mock} />
              </Suspense>
            </div>
            <div style={{ background: 'var(--surface)', borderRadius: 16, border: '1px solid var(--border)', padding: '16px 20px', minWidth: 0 }}>
              <Suspense fallback={<WidgetFallback />}>
                <ChangesPanel changes={changes} mock={mock} />
              </Suspense>
            </div>
          </div>
          <div style={{ background: 'var(--surface)', borderRadius: 16, border: '1px solid var(--border)', padding: '16px 20px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
            <div>
              <div style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2, marginBottom: 6 }}>
                🏭 SUPPLY CHAIN EXPOSURE
              </div>
              {exposure && exposure.suppliers.length > 0 ? (
                <div style={{ fontSize: 13, color: 'var(--text)' }}>
                  <strong style={{ color: exposure.exposure_score > 0 ? RISK_COLOR.high : RISK_COLOR.low, fontFamily: 'Space Mono,monospace' }}>
                    {exposure.exposure_score}%
                  </strong>{' '}
                  of spend in high-risk regions · {exposure.flagged_suppliers} flagged supplier(s) · {exposure.flagged_routes} flagged route(s)
                </div>
              ) : (
                <div style={{ fontSize: 13, color: 'var(--text2)' }}>
                  Add your suppliers and shipping routes to measure portfolio spend exposure.
                </div>
              )}
            </div>
            <Link to="/suppliers" style={{ fontSize: 12, fontWeight: 700, color: 'var(--blue)', textDecoration: 'none', border: '1px solid var(--border2)', borderRadius: 8, padding: '7px 14px' }}>
              Manage Suppliers →
            </Link>
          </div>
          <div style={{ background: 'var(--surface)', borderRadius: 16, border: '1px solid var(--border)', padding: '16px 20px' }}>
            <Suspense fallback={<WidgetFallback />}>
              <CategoryChart data={categoryData} />
            </Suspense>
          </div>
        </div>
      </main>
      <Suspense fallback={null}>
        <AIChat />
      </Suspense>
      <ToastContainer />
      <footer style={{ padding: '2rem', textAlign: 'center' }}>
        <p style={{ fontSize: 10, fontFamily: 'Space Mono,monospace', color: 'var(--muted)', letterSpacing: 2 }}>SUPPLYGUARD · AI-POWERED RISK ARCHITECTURE · 2026</p>
      </footer>
    </div>
  );
};

export default App;
