import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { Library } from './Library'

const doc = {
  id: 'doc_' + 'a'.repeat(64), name: 'atlas.pdf', pages: 3, chunks: 2, warnings: { 3: 'no_text' },
}

afterEach(() => vi.unstubAllGlobals())

it('rejects corrupted page metadata and retries the listing', async () => {
  const user = userEvent.setup()
  vi.stubGlobal('fetch', vi.fn()
    .mockResolvedValueOnce(Response.json([{ ...doc, warnings: { 4: 'unknown' } }]))
    .mockResolvedValueOnce(Response.json([doc])))
  render(<Library />)
  expect(await screen.findByRole('alert')).toHaveTextContent('Library unavailable')
  await user.click(screen.getByRole('button', { name: 'Retry library' }))
  expect(await screen.findByText('atlas.pdf')).toBeVisible()
  await user.click(screen.getByText('Review 1 page'))
  expect(screen.getByText(/Page 3 .*No embedded text/)).toBeVisible()
})

it('disables concurrent imports and reports a rejected PDF without exposing raw details', async () => {
  const user = userEvent.setup()
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  const fetch = vi.fn().mockResolvedValueOnce(Response.json([])).mockReturnValueOnce(pending)
  vi.stubGlobal('fetch', fetch)
  render(<Library />)
  await screen.findByText('No documents yet')
  const file = new File(['fixture'], 'été.pdf', { type: 'application/pdf' })
  await user.upload(screen.getByLabelText('Choose PDF'), file)
  expect(screen.getByRole('button', { name: 'Importing…' })).toBeDisabled()
  expect(fetch).toHaveBeenLastCalledWith('/api/documents', expect.objectContaining({
    method: 'POST', body: file,
    headers: { 'Content-Type': 'application/pdf', 'X-Document-Name': encodeURIComponent(file.name) },
  }))
  finish(Response.json({ detail: 'encrypted', internal: 'private' }, { status: 422 }))
  expect(await screen.findByRole('alert')).toHaveTextContent('unencrypted')
  expect(screen.queryByText(/private/)).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Import PDF' })).toBeEnabled()
})

it('hides import in read-only workspaces', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json([doc])))
  render(<Library readOnly />)
  expect(await screen.findByText('Read-only')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Import PDF' })).not.toBeInTheDocument()
})

it('refuses oversized files before upload', async () => {
  const user = userEvent.setup()
  const fetch = vi.fn().mockResolvedValueOnce(Response.json([]))
  vi.stubGlobal('fetch', fetch)
  render(<Library />)
  await screen.findByText('No documents yet')
  const file = new File(['fixture'], 'large.pdf', { type: 'application/pdf' })
  Object.defineProperty(file, 'size', { value: 8 * 1024 * 1024 + 1 })
  await user.upload(screen.getByLabelText('Choose PDF'), file)
  expect(await screen.findByRole('alert')).toHaveTextContent('8 MiB')
  expect(fetch).toHaveBeenCalledTimes(1)
})
