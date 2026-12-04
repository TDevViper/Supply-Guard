import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { fetchDashboard, MOCK_NEWS, MOCK_RISK } from '../services/api'
import { flagFor } from '../constants'
import RiskAlertBanner from '../components/RiskAlertBanner'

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
