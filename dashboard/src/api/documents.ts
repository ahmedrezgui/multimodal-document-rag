const warnings = {
  no_text: 'No embedded text. Review the original page.',
  extraction_failed: 'Text extraction failed.',
  contains_images: 'Images present. Only embedded text was extracted.',
  image_check_failed: 'Image inspection failed. Embedded text is available.',
}

type Warning = keyof typeof warnings

export interface DocumentSummary {
  id: string
  name: string
  pages: number
  chunks: number
  warnings: Record<string, Warning>
}

export function explainWarning(code: Warning) {
  return warnings[code]
}

function isSummary(value: unknown): value is DocumentSummary {
  if (!value || typeof value !== 'object') return false
  const doc = value as Partial<DocumentSummary>
  return typeof doc.id === 'string' && /^doc_[a-f0-9]{64}$/.test(doc.id)
    && typeof doc.name === 'string' && doc.name.length > 0
    && typeof doc.pages === 'number' && Number.isInteger(doc.pages) && doc.pages > 0
    && typeof doc.chunks === 'number' && Number.isInteger(doc.chunks) && doc.chunks >= 0
    && !!doc.warnings && typeof doc.warnings === 'object' && !Array.isArray(doc.warnings)
    && Object.entries(doc.warnings).every(([page, code]) =>
      /^[1-9]\d*$/.test(page) && Number(page) <= doc.pages!
      && typeof code === 'string' && Object.hasOwn(warnings, code))
}

const messages = new Map([
  ['busy', 'Another import is running. Try again in a moment.'],
  ['read_only', 'This workspace is read-only.'],
  ['too_large', 'Choose a PDF up to 8 MiB.'],
  ['encrypted', 'Choose an unencrypted PDF.'],
  ['invalid_name', 'Use a shorter file name ending in .pdf.'],
  ['invalid_pdf', 'This PDF could not be read. Check the file and try again.'],
  ['page_limit', 'Choose a PDF with 1 to 100 pages.'],
  ['text_limit', 'The PDF exceeds the extracted text limit. Try a smaller file.'],
  ['timeout', 'Extraction timed out. Try a smaller PDF.'],
  ['storage_unavailable', 'Check storage permissions and available disk space.'],
])

export async function recentDocuments(signal: AbortSignal): Promise<DocumentSummary[]> {
  const response = await fetch('/api/documents', {
    signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
    cache: 'no-store',
  })
  if (!response.ok) throw new Error('Library unavailable')
  const data: unknown = await response.json()
  if (!Array.isArray(data) || !data.every(isSummary)) throw new Error('Invalid library response')
  return data
}

export async function upload(file: File): Promise<DocumentSummary> {
  if (file.size > 8 * 1024 * 1024) throw new Error(messages.get('too_large'))
  if (!file.name.toLowerCase().endsWith('.pdf')) throw new Error('Choose a PDF file.')

  let response: Response
  let data: unknown
  try {
    response = await fetch('/api/documents', {
      method: 'POST',
      headers: { 'Content-Type': 'application/pdf', 'X-Document-Name': encodeURIComponent(file.name) },
      body: file,
      signal: AbortSignal.timeout(40000),
    })
    data = await response.json()
  } catch (error) {
    throw new Error('Import could not be confirmed. Refresh the library before retrying.', { cause: error })
  }
  if (!response.ok) {
    const detail = data && typeof data === 'object' && 'detail' in data ? data.detail : null
    const reason = typeof detail === 'string' ? messages.get(detail) : null
    throw new Error(reason ?? 'Import failed. Check the API connection and try again.')
  }
  if (!isSummary(data)) throw new Error('Unexpected import response. Refresh the library.')
  return data
}
