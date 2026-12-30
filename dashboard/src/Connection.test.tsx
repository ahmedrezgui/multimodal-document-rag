import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { Connection } from './Connection'

const healthy = { status: 'ok', environment: 'test', version: '0.2.4' }

afterEach(() => vi.unstubAllGlobals())

it('checks the local endpoint, disables duplicate requests and cancels on unmount', () => {
  const fetchMock = vi.fn(() => new Promise<Response>(() => {}))
  vi.stubGlobal('fetch', fetchMock)
  const { unmount } = render(<Connection />)
  expect(screen.getByRole('status')).toHaveTextContent('Checking')
  expect(screen.getByRole('button')).toBeDisabled()
  expect(fetchMock).toHaveBeenCalledWith('/api/health', expect.objectContaining({ cache: 'no-store' }))
  unmount()
  expect(fetchMock).toHaveBeenCalledWith('/api/health', expect.objectContaining({
    signal: expect.objectContaining({ aborted: true }),
  }))
})

it('recovers after an HTTP error without displaying the server body', async () => {
  const user = userEvent.setup()
  vi.stubGlobal('fetch', vi.fn()
    .mockResolvedValueOnce(new Response('internal details', { status: 503 }))
    .mockResolvedValueOnce(Response.json(healthy)))
  render(<Connection />)
  expect(await screen.findByText(/HTTP 503/)).toBeVisible()
  expect(screen.queryByText(/internal details/)).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Retry connection' }))
  expect(await screen.findByText('Connected')).toBeVisible()
  expect(screen.getByText('v0.2.4')).toBeVisible()
  expect(screen.getByText('test')).toBeVisible()
})

it.each([null, {}, { ...healthy, status: 'bad' }, { ...healthy, version: ' ' },
  { ...healthy, environment: 'invalid' }])('rejects invalid JSON fields in %j', async data => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(data)))
  render(<Connection />)
  expect(await screen.findByText(/Unexpected health response/)).toBeVisible()
})

it('explains a non-JSON proxy response', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>')))
  render(<Connection />)
  expect(await screen.findByText(/Expected JSON/)).toBeVisible()
})

it('removes stale success details after a network failure', async () => {
  const user = userEvent.setup()
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(Response.json(healthy))
    .mockRejectedValueOnce(new TypeError('offline')))
  render(<Connection />)
  await screen.findByText('Connected')
  await user.click(screen.getByRole('button', { name: 'Check connection' }))
  expect(await screen.findByText(/Cannot reach/)).toBeVisible()
  expect(screen.queryByText('v0.2.4')).not.toBeInTheDocument()
})

it('reports a timed out check', async () => {
  const timeout = vi.spyOn(AbortSignal, 'timeout').mockReturnValue(AbortSignal.abort())
  try {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new DOMException('timeout')))
    render(<Connection />)
    expect(await screen.findByText(/within 5 seconds/)).toBeVisible()
    expect(timeout).toHaveBeenCalledWith(5000)
  } finally {
    timeout.mockRestore()
  }
})
