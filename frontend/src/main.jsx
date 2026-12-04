import { StrictMode, Suspense, lazy } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Navbar from './components/Navbar'
import './index.css'

const Home = lazy(() => import('./pages/Home'))
const App = lazy(() => import('./App.jsx'))
const Suppliers = lazy(() => import('./pages/Suppliers'))
const Alerts = lazy(() => import('./pages/Alerts'))

try {
  document.documentElement.setAttribute('data-theme', localStorage.getItem('sg-theme') === 'light' ? 'light' : 'dark')
} catch { /* storage unavailable: stay on dark */ }

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <Navbar />
      <Suspense fallback={<div style={{ minHeight: '100vh', background: 'var(--bg)', paddingTop: 80, textAlign: 'center', color: 'var(--muted2)' }}>Loading…</div>}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/dashboard" element={<App />} />
          <Route path="/suppliers" element={<Suppliers />} />
          <Route path="/alerts" element={<Alerts />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  </StrictMode>
)
