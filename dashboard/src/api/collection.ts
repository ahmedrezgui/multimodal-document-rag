import type { DocumentSummary } from './documents'
import { validateResult, type Hit } from './query'

export interface ScopedHit extends Hit {
  document_id: string
}

export async function searchSelection(docs: DocumentSummary[], question: string, signal: AbortSignal) {
  const r = await fetch('/api/collection/query', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    signal: AbortSignal.any([signal, AbortSignal.timeout(20000)]),
    body: JSON.stringify({ question, document_ids: docs.map(d => d.id), k: 5 }),
  })
  if (!r.ok) throw new Error('Collection query failed')
  const rows: ScopedHit[] = await r.json()
  if (!Array.isArray(rows) || rows.length > 5) throw new Error('Invalid evidence')
  for (const hit of rows) {
    const doc = docs.find(d => d.id === hit.document_id)
    if (!doc) throw new Error('Unexpected document')
    validateResult({ document_id: doc.id, evidence: [hit], answer: null }, doc)
  }
  return rows
}
