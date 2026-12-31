import type { DocumentSummary } from './documents'

export const methods = {
  bm25: 'BM25 · keywords',
  dense: 'MiniLM · semantic',
  hybrid: 'Hybrid · rank fusion',
  reranked: 'Hybrid · reranked',
  ocr: 'BM25 + local OCR',
  visual: 'Visual · page images',
  multimodal: 'Visual + keywords',
}

export interface Hit {
  id: string
  page: number
  text: string
  source: 'text' | 'image' | 'ocr'
}
export interface Result {
  document_id: string
  evidence: Hit[]
  answer: null | {
    status: 'supported' | 'insufficient' | 'conflicting'
    text: string
    citations: string[]
  }
}

export async function localModelsEnabled() {
  const response = await fetch('/api/options', { signal: AbortSignal.timeout(5000) })
  return response.ok && (await response.json())?.local_models === true
}

export function validateResult(data: unknown, doc: DocumentSummary): Result {
  const result = data as Result
  const valid = result?.document_id === doc.id && Array.isArray(result.evidence) &&
    result.evidence.every(hit => Number.isInteger(hit?.page) && hit.page > 0 && hit.page <= doc.pages
      && typeof hit.id === 'string' && hit.id.startsWith(`${doc.id}:p${hit.page}:`)
      && typeof hit.text === 'string' && ['text', 'image', 'ocr'].includes(hit.source))
  const answer = result?.answer
  if (!valid || (answer !== null && (
    !answer || !['supported', 'insufficient', 'conflicting'].includes(answer.status)
    || typeof answer.text !== 'string' || !Array.isArray(answer.citations)
    || (answer.status === 'supported' && !answer.citations.length)
    || answer.citations.some(id => !result.evidence.some(hit => hit.id === id))
  ))) throw new Error('Evidence could not be verified. Refresh the library.')
  return result
}

export async function query(doc: DocumentSummary, question: string, method: string,
  answerMode: string, signal: AbortSignal) {
  const response = await fetch(`/api/documents/${doc.id}/query`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, method, answer_mode: answerMode, k: 3 }),
    signal: AbortSignal.any([signal, AbortSignal.timeout(210000)]),
  })
  if (response.status === 404) throw new Error('Document removed. Return to the library.')
  if (response.status === 429) throw new Error('Another request is running. Retry shortly.')
  if (response.status === 503) throw new Error('Check local model availability or try BM25 with excerpts.')
  if (!response.ok) throw new Error('Could not complete the search. Try BM25 on a smaller PDF.')
  return validateResult(await response.json(), doc)
}

export async function removeDocument(doc: DocumentSummary) {
  const response = await fetch(`/api/documents/${doc.id}`, { method: 'DELETE', signal: AbortSignal.timeout(5000) })
  if (!response.ok) throw new Error('Could not delete document. Refresh the library.')
}
