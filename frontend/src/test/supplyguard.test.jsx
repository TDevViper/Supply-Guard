import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { fetchDashboard, MOCK_NEWS, MOCK_RISK } from '../services/api'
import { flagFor } from '../constants'
import RiskAlertBanner from '../components/RiskAlertBanner'
import TrendChart from '../components/TrendChart'
import ChangesPanel from '../components/ChangesPanel'
import AlertCard from '../components/AlertCard'
import Suppliers from '../pages/Suppliers'
import Alerts from '../pages/Alerts'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('fetchDashboard', () => {
  it('returns mock: true with demo data when fetch fails', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('Network down'))
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})

    const res = await fetchDashboard()

    expect(res.mock).toBe(true)
    expect(res.news).toEqual(MOCK_NEWS)
    expect(res.risks).toEqual(MOCK_RISK)
    expect(warnSpy).toHaveBeenCalledTimes(1)
  })
})

describe('flagFor', () => {
  it('returns known country flags and falls back to globe for unknown countries', () => {
    expect(flagFor('India')).toBe('🇮🇳')
    expect(flagFor('United States')).toBe('🇺🇸')
    expect(flagFor('Atlantis')).toBe('🌐')
    expect(flagFor('')).toBe('🌐')
    expect(flagFor(undefined)).toBe('🌐')
  })
})

describe('RiskAlertBanner', () => {
  it('renders nothing when there are no high-risk countries', () => {
    const { container } = render(<RiskAlertBanner countries={[]} onClose={() => {}} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('renders the right count and truncated country list', () => {
    const countries = ['India', 'Germany', 'Japan', 'China', 'United States']
    render(<RiskAlertBanner countries={countries} onClose={() => {}} />)

    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('5 regions at high risk:')
    expect(alert).toHaveTextContent('India, Germany, Japan, China +1 more')
  })

  it('uses singular wording for 1 country and calls onClose when dismissed', () => {
    const onClose = vi.fn()
    render(<RiskAlertBanner countries={['India']} onClose={onClose} />)

    expect(screen.getByRole('alert')).toHaveTextContent('1 region at high risk: India')
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss alert' }))
    expect(onClose).toHaveBeenCalledTimes(1)
  })
})

describe('TrendChart', () => {
  it('shows collecting data state when fewer than 2 days exist', () => {
    const oneDayTrend = {
      days: 7,
      active_days: 1,
      series: [{ date: '2026-12-04', high: 2, medium: 3, low: 1, total: 6 }],
    }
    render(<TrendChart trend={oneDayTrend} mock={false} />)
    expect(screen.getByTestId('trend-collecting')).toHaveTextContent('Collecting data…')
    expect(screen.getByText('1 / 7 DAYS WITH DATA')).toBeInTheDocument()
  })

  it('renders chart view when 2 or more days of data exist', () => {
    const multiDayTrend = {
      days: 7,
      active_days: 3,
      series: [
        { date: '2026-12-02', high: 1, medium: 1, low: 0, total: 2 },
        { date: '2026-12-03', high: 0, medium: 2, low: 1, total: 3 },
        { date: '2026-12-04', high: 2, medium: 1, low: 0, total: 3 },
      ],
    }
    render(<TrendChart trend={multiDayTrend} mock={false} />)
    expect(screen.queryByTestId('trend-collecting')).not.toBeInTheDocument()
    expect(screen.getByText('3 / 7 DAYS WITH DATA')).toBeInTheDocument()
  })
})

describe('ChangesPanel', () => {
  it('renders region transitions and new high-risk events', () => {
    const changes = {
      since: '2026-12-03T00:00:00+00:00',
      region_changes: [
        { country: 'India', from_risk: 'medium', to_risk: 'high', direction: 'escalated', event: 'Flood hits port', category: 'weather' },
      ],
      new_high_events: [
        { id: 10, title: 'Flood hits port', country: 'India', category: 'weather', fetched_at: '2026-12-04T08:00:00+00:00' },
      ],
    }
    render(<ChangesPanel changes={changes} mock={false} />)
    expect(screen.getByText('1 SHIFT · 1 HIGH')).toBeInTheDocument()
    expect(screen.getByText(/MEDIUM → HIGH/)).toBeInTheDocument()
    expect(screen.getByText('NEW HIGH')).toBeInTheDocument()
    expect(screen.getAllByText(/Flood hits port/).length).toBe(2)
  })
})

describe('AlertCard', () => {
  it('shows source count badge when clustered across multiple sources', () => {
    render(
      <AlertCard
        item={{
          id: 1,
          title: 'Major flood disrupts Yangtze ports',
          country: 'China',
          risk: 'high',
          category: 'weather',
          time: '2026-12-04',
          source_count: 3,
          explanation: 'Matched weather keywords (flood); region: China',
        }}
      />
    )
    expect(screen.getByText('3 sources')).toBeInTheDocument()
  })

  it('reveals explanation on click and submits feedback correction', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      json: async () => ({ id: 1 }),
    })

    render(
      <AlertCard
        item={{
          id: 7,
          title: 'Port congestion slows cranes in Mumbai',
          country: 'India',
          risk: 'high',
          category: 'transport',
          method: 'rules',
          time: '2026-12-04',
          explanation: 'Matched transport keywords (port, congestion); region: India',
        }}
      />
    )

    fireEvent.click(screen.getByText('Port congestion slows cranes in Mumbai'))
    expect(screen.getByText(/Matched transport keywords/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Wrong rating?' }))
    fireEvent.change(screen.getByLabelText('Corrected risk'), { target: { value: 'medium' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText('Saved ✓')).toBeInTheDocument()
    expect(fetchSpy).toHaveBeenCalledWith(
      '/api/feedback',
      expect.objectContaining({ method: 'POST' })
    )
  })
})

describe('Suppliers page', () => {
  it('validates supplier form locally and displays CSV import row errors', async () => {
    const emptyExposure = {
      exposure_score: 0,
      total_spend_share: 0,
      high_spend: 0,
      medium_spend: 0,
      low_spend: 0,
      flagged_suppliers: 0,
      flagged_routes: 0,
      suppliers: [],
      routes: [],
    }
    const afterImportExposure = {
      ...emptyExposure,
      exposure_score: 25,
      total_spend_share: 25,
      high_spend: 25,
      flagged_suppliers: 1,
      suppliers: [
        {
          id: 1,
          name: 'Acme Chips',
          country: 'Taiwan',
          city: 'Hsinchu',
          category: 'semiconductors',
          spend_share: 25,
          risk: 'high',
          matching_events: 1,
          alternatives: [{ country: 'France', risk: 'low', score: 20 }],
          created_at: '2026-12-04T00:00:00Z',
        },
      ],
    }

    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, opts) => {
      if (url === '/api/exposure' && !opts) {
        const calls = fetchSpy.mock.calls.filter(([u]) => u === '/api/exposure').length
        return { ok: true, status: 200, json: async () => (calls <= 1 ? emptyExposure : afterImportExposure) }
      }
      if (url === '/api/suppliers/import' && opts?.method === 'POST') {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            imported: 1,
            skipped: 1,
            errors: ['Row 3: spend_share must be between 0 and 100'],
            suppliers: afterImportExposure.suppliers,
          }),
        }
      }
      return { ok: true, status: 200, json: async () => ({}) }
    })

    render(<Suppliers />)
    await screen.findByText('Suppliers, Routes & Exposure')

    // Invalid form spend_share > 100 triggers local validation without POST /api/suppliers.
    fireEvent.change(screen.getByLabelText('Supplier name'), { target: { value: 'Bad Co' } })
    fireEvent.change(screen.getByLabelText('Supplier country'), { target: { value: 'China' } })
    fireEvent.change(screen.getByLabelText('Spend share'), { target: { value: '150' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add Supplier' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Spend share must be a number between 0 and 100.')

    // CSV import shows clear error for malformed row and updates table with valid row.
    fireEvent.change(screen.getByLabelText('Supplier CSV'), {
      target: { value: 'name,country,city,category,spend_share\nAcme Chips,Taiwan,Hsinchu,semiconductors,25\nBad,Japan,Tokyo,chips,200' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Import CSV' }))

    expect(await screen.findByText('Row 3: spend_share must be between 0 and 100')).toBeInTheDocument()
    expect(await screen.findByText('Acme Chips')).toBeInTheDocument()
  })
})

describe('Alerts page', () => {
  it('renders alert rules/history and creates a new watchlist rule', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, opts) => {
      if (url === '/api/alerts/rules' && !opts) {
        return { ok: true, status: 200, json: async () => [] }
      }
      if (url === '/api/alerts/history') {
        return {
          ok: true,
          status: 200,
          json: async () => [
            {
              id: 1,
              rule_id: 1,
              rule_name: 'Taiwan Watch',
              headline_id: 5,
              event_key: 'cluster:5',
              risk: 'high',
              category: 'weather',
              country: 'Taiwan',
              title: 'Typhoon hits Taiwan',
              channel: 'in_app',
              status: 'logged',
              attempts: 1,
              error: '',
              created_at: '2026-12-04T10:00:00+00:00',
            },
          ],
        }
      }
      if (url === '/api/exposure') {
        return { ok: true, status: 200, json: async () => ({ suppliers: [] }) }
      }
      if (url === '/api/alerts/rules' && opts?.method === 'POST') {
        return { ok: true, status: 201, json: async () => ({ id: 2, name: 'China Watch' }) }
      }
      return { ok: true, status: 200, json: async () => ({}) }
    })

    render(<Alerts />)
    expect(await screen.findByText('Typhoon hits Taiwan')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Rule name'), { target: { value: 'China Watch' } })
    fireEvent.change(screen.getByLabelText('Watch region'), { target: { value: 'China' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create Rule' }))

    expect(await screen.findByText(/Alert rule created/)).toBeInTheDocument()
    expect(fetchSpy).toHaveBeenCalledWith(
      '/api/alerts/rules',
      expect.objectContaining({ method: 'POST' })
    )
  })
})

describe('AlertCard source link and map focus', () => {
  it('renders external source article link and triggers map locate callback', () => {
    const onLocateCountry = vi.fn()
    render(
      <AlertCard
        item={{
          id: 9,
          title: 'Red Sea shipping reroutes',
          country: 'Middle East',
          risk: 'high',
          category: 'war',
          time: '2026-12-04',
          url: 'https://example.com/article/1',
        }}
        onLocateCountry={onLocateCountry}
      />
    )
    const link = screen.getByRole('link', { name: /Open source article/ })
    expect(link).toHaveAttribute('href', 'https://example.com/article/1')
    expect(link).toHaveAttribute('target', '_blank')

    fireEvent.click(screen.getByText('Red Sea shipping reroutes'))
    expect(onLocateCountry).toHaveBeenCalledWith('Middle East')
  })
})
