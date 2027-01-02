import { useEffect, useRef, useState } from 'react'
import type { DocumentSummary } from './api/documents'
import { searchSelection, type ScopedHit } from './api/collection'

export function Collection({ docs, open }: {
  docs: DocumentSummary[], open: (doc: DocumentSummary, page: number) => void
}) {
  const [question, setQuestion] = useState('')
  const [results, setResults] = useState<ScopedHit[]>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(false)
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])

  async function search() {
    setError(false)
    setResults(undefined)
    setBusy(true)
    active.current = new AbortController()
    try {
      setResults(await searchSelection(docs, question, active.current.signal))
    } catch {
      setError(true)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="border-b border-line bg-tint p-5 text-sm" aria-label="Collection search">
      <form onSubmit={e => { e.preventDefault(); void search() }} className="flex flex-wrap gap-2">
        <input aria-label="Search selected PDFs" placeholder="Search across selected PDFs" dir="auto"
          className="min-w-0 flex-auto rounded-lg border border-line bg-surface px-3 py-3"
          maxLength={500} required value={question} disabled={busy}
          onChange={e => { setQuestion(e.target.value); setResults(undefined); setError(false) }} />
        <button disabled={busy || !question.trim()} className="action primary disabled:opacity-60">
          {busy ? 'Searching…' : `Search ${docs.length} PDFs`}
        </button>
      </form>
      {error && <p className="mt-3 text-error" role="alert">Search failed. Refresh the library and retry.</p>}
      {results && <div className="mt-4 space-y-2" aria-live="polite">
        <p className="font-semibold">{results.length ? `BM25 · ${results.length} matching pages shown` : 'No matching pages.'}</p>
        {results.map(hit => {
          const doc = docs.find(d => d.id === hit.document_id)!
          return <button key={hit.id} className="panel block w-full p-4 text-left hover:border-brand"
            onClick={() => open(doc, hit.page)}>
            <span className="font-semibold text-brand wrap-anywhere">{doc.name} · Page {hit.page}</span>
            <span dir="auto" className="mt-1 line-clamp-2 text-start text-muted wrap-anywhere">{hit.text}</span>
          </button>
        })}
      </div>}
    </section>
  )
}
