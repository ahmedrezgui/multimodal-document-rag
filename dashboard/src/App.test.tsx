import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { App } from './App'

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn((path: string) => path === '/api/documents'
    ? Promise.resolve(Response.json([])) : new Promise<Response>(() => {})))
})

afterEach(() => {
  window.history.replaceState(null, '', '/')
  vi.unstubAllGlobals()
})

it('explains the empty library and links back from the guide', async () => {
  vi.stubGlobal('scrollTo', vi.fn())
  const user = userEvent.setup()
  render(<App />)
  expect(await screen.findByRole('heading', { name: 'No documents yet' })).toBeVisible()
  await user.click(screen.getByRole('link', { name: 'View workspace guide' }))
  expect(await screen.findByRole('heading', { name: 'Workspace guide' })).toBeVisible()
  expect(screen.getByRole('link', { name: 'Guide' })).toHaveAttribute('aria-current', 'page')
  await user.click(screen.getByRole('link', { name: 'Back to workspace' }))
  expect(await screen.findByRole('heading', { name: 'Document workspace' })).toBeVisible()
})

it('switches between the dark and light themes', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'Use dark theme' }))
  expect(document.documentElement).toHaveClass('dark')
  await user.click(screen.getByRole('button', { name: 'Use light theme' }))
  expect(document.documentElement).not.toHaveClass('dark')
})
