import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Navbar from './components/Navbar'
import Home from './pages/Home'
import Suppliers from './pages/Suppliers'
import Alerts from './pages/Alerts'
import App from './App.jsx'
import './index.css'

try {
  document.documentElement.setAttribute('data-theme', localStorage.getItem('sg-theme') === 'light' ? 'light' : 'dark')
} catch { /* storage unavailable: stay on dark */ }

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <Navbar />
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/dashboard" element={<App />} />
        <Route path="/suppliers" element={<Suppliers />} />
        <Route path="/alerts" element={<Alerts />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>
)
