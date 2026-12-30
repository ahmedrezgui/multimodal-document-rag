import { expect, test } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { join } from 'node:path'

test('displays live API metadata and recovers from an interrupted check', async ({ page }, info) => {
  const response = await page.request.get('http://127.0.0.1:8000/api/health')
  expect(response.ok()).toBe(true)
  const health = await response.json()
  expect(health.status).toBe('ok')

  await page.goto('/')
  const status = page.getByRole('status')
  await expect(status).toContainText('Connected')
  await expect(status).toContainText(`v${health.version}`)
  await expect(status).toContainText(health.environment)
  await expect(page.getByRole('button', { name: 'Import PDF' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Check connection' })).toBeEnabled()
  await page.screenshot({ path: info.outputPath('workspace.png'), fullPage: true, animations: 'disabled' })

  await page.route('**/api/health', route => route.abort(), { times: 1 })
  await page.getByRole('button', { name: 'Check connection' }).click()
  await expect(status).toContainText('Unavailable')
  await page.getByRole('button', { name: 'Retry connection' }).click()
  await expect(status).toContainText('Connected')
})

test('supports navigation and a narrow screen without horizontal overflow', async ({ page }, info) => {
  await page.setViewportSize({ width: 360, height: 800 })
  await page.goto('/')
  await expect(page.getByRole('status')).toContainText('Connected')
  await page.getByRole('button', { name: 'Use dark theme' }).click()
  await page.screenshot({ path: info.outputPath('mobile.png'), fullPage: true, animations: 'disabled' })
  const width = () => page.evaluate(() => document.documentElement.scrollWidth)
  expect(await width()).toBeLessThanOrEqual(360)
  await page.getByRole('link', { name: 'Guide', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Workspace guide' })).toBeVisible()
  expect(await width()).toBeLessThanOrEqual(360)
  await page.goBack()
  await expect(page.getByRole('heading', { name: 'Document library' })).toBeVisible()
})

test('imports a real PDF, persists page warnings and deduplicates', async ({ page }, info) => {
  const corpus = info.outputPath('corpus')
  execFileSync('uv', ['run', '--locked', 'python', '../scripts/build_corpus.py', '--output', corpus])
  await page.goto('/')
  const input = page.getByLabel('Choose PDF')
  await expect(page.getByRole('button', { name: 'Import PDF' })).toBeVisible()
  await input.setInputFiles(join(corpus, 'atlas.pdf'))
  await expect(page.getByText('atlas.pdf')).toBeVisible()
  await page.reload()
  await page.getByText('Review 1 page').click()
  await expect(page.getByText(/Page 3 .*No embedded text/)).toBeVisible()
  await page.screenshot({ path: info.outputPath('library.png'), fullPage: true, animations: 'disabled' })
  await input.setInputFiles(join(corpus, 'atlas.pdf'))
  await expect(page.getByRole('button', { name: 'Import PDF' })).toBeEnabled()
  await expect(page.getByRole('listitem')).toHaveCount(1)
})
