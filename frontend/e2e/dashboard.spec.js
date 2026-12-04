import { test, expect } from '@playwright/test'

test('dashboard end-to-end flow: filter, map click, chat, theme, and mobile layout', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/dashboard')

  await expect(page.getByText('LIVE INTEL FEED')).toBeVisible()
  await expect(page.getByText('AI BRIEFING')).toBeVisible()

  // Filter by high risk
  await page.getByRole('button', { name: 'high', exact: true }).click()
  await expect(page.getByRole('button', { name: 'high', exact: true })).toHaveAttribute('aria-pressed', 'true')
  await page.getByRole('button', { name: 'all', exact: true }).click()

  // Click a map marker to filter the feed by country, then clear filter
  const marker = page.locator('path.leaflet-interactive').first()
  await expect(marker).toBeVisible()
  await marker.click({ force: true })
  const clearChip = page.locator('button[aria-label^="Clear region filter "]')
  await expect(clearChip).toBeVisible()
  await clearChip.click()
  await expect(clearChip).toBeHidden()

  // Open chat and ask a question
  await page.getByRole('button', { name: 'Open Risk Analyst AI' }).click()
  await page.getByRole('button', { name: 'What is the biggest risk today?' }).click()
  await expect(page.getByText(/Biggest risk right now:/)).toBeVisible()
  await page.getByRole('button', { name: 'Close Risk Analyst AI' }).click()

  // Toggle theme and confirm persistence across reload
  const beforeTheme = await page.locator('html').getAttribute('data-theme')
  await page.locator('nav button[aria-label*="theme"]').click()
  const expectedTheme = beforeTheme === 'light' ? 'dark' : 'light'
  await expect(page.locator('html')).toHaveAttribute('data-theme', expectedTheme)
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', expectedTheme)

  // Check zero horizontal overflow at 375px, 768px, and 1440px
  for (const width of [375, 768, 1440]) {
    await page.setViewportSize({ width, height: 812 })
    const noOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth
    )
    expect(noOverflow).toBe(true)
  }
})
