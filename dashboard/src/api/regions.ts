import type { DocumentSummary } from './documents'

export interface Region {
  kind: 'match' | 'image'
  left: number
  right: number
  top: number
  bottom: number
}

export function validateRegions(data: unknown): Region[] {
  if (!Array.isArray(data) || data.length > 208 || !data.every((box: Region) =>
    box && ['match', 'image'].includes(box.kind)
    && [box.left, box.right, box.top, box.bottom].every(n => Number.isFinite(n) && n >= 0 && n <= 1)
    && box.left < box.right && box.top < box.bottom)) throw new Error('Invalid page geometry')
  return data
}

export async function regions(doc: DocumentSummary, page: number, question: string, signal: AbortSignal) {
  const terms = Array.from(new Set(question.match(/[\p{L}\p{N}]+/gu) ?? []))
    .filter(word => word.length <= 64).sort((a, b) => b.length - a.length).slice(0, 6)
  const response = await fetch(`/api/documents/${doc.id}/pages/${page}/regions`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ terms }), signal: AbortSignal.any([signal, AbortSignal.timeout(15000)]),
  })
  if (!response.ok) throw new Error('Cannot locate regions')
  return validateRegions(await response.json())
}
