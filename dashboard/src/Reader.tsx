import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ChevronLeft, ChevronRight, FileText, Search, Trash2, ZoomIn, ZoomOut } from 'lucide-react'
import { explainWarning, type DocumentSummary } from './api/documents'
import { localModelsEnabled, methods, query, removeDocument, type Result } from './api/query'

function Preview({ doc, page, navigate }: {
  doc: DocumentSummary, page: number, navigate: (page: number) => void
}) {
  const [zoom, setZoom] = useState(false)
  const [failed, setFailed] = useState(false)
  const warning = doc.warnings[page]
  return (
    <section id="preview" tabIndex={-1} aria-label="Source preview" className="panel min-w-0 overflow-hidden">
      <div className="flex items-center justify-between gap-1 border-b border-line px-3 py-2 text-sm">
        <span className="hidden items-center gap-2 font-semibold sm:flex"><FileText size={17} /> Source</span>
        <div className="flex items-center gap-1 tabular-nums">
          <button aria-label="Previous page" disabled={page === 1} onClick={() => navigate(page - 1)}
            className="action disabled:opacity-30"><ChevronLeft size={18} /></button>
          Page {page} of {doc.pages}
          <button aria-label="Next page" disabled={page === doc.pages} onClick={() => navigate(page + 1)}
            className="action disabled:opacity-30"><ChevronRight size={18} /></button>
        </div>
        <button aria-label={zoom ? 'Fit page' : 'Zoom in'} className="action" onClick={() => setZoom(!zoom)}>
          {zoom ? <ZoomOut size={18} /> : <ZoomIn size={18} />}
        </button>
      </div>
      {warning && <p className="bg-tint px-4 py-3 text-sm">{explainWarning(warning)}</p>}
      <div className="max-h-[70vh] overflow-auto bg-slate-200 p-4">
        {failed ? <button className="action primary" onClick={() => setFailed(false)}>Retry page</button>
          : <img src={`/api/documents/${doc.id}/pages/${page}`} onError={() => setFailed(true)}
              alt={`${doc.name}, page ${page}`} className={`mx-auto bg-white shadow-md ${zoom ? 'w-[165%] max-w-none' : 'w-full'}`} />}
      </div>
    </section>
  )
}

function Findings({ result, page, navigate }: {
  result: Result, page: number, navigate: (page: number) => void
}) {
  const { answer, evidence } = result
  return (
    <div className="mt-5 space-y-5 text-sm/6" aria-live="polite">
      {answer && <section className="rounded-xl border border-brand/15 bg-tint p-5">
        <h2 className="mb-2 font-semibold text-brand">Answer</h2>
        <p className="wrap-anywhere text-base">{answer.status === 'supported' ? answer.text :
          answer.status === 'conflicting' ? 'Sources disagree. Check the cited pages.' :
          'Insufficient evidence for an answer. Try a more specific question.'}</p>
        {answer.citations.map(id => {
          const hit = evidence.find(item => item.id === id)!
          return <button key={id} onClick={() => navigate(hit.page)}
            className="mt-3 mr-2 rounded-lg border border-brand/25 bg-surface px-3 py-1.5 font-semibold text-brand">
            Cite · Page {hit.page}
          </button>
        })}
        {answer.citations.some(id => evidence.some(hit => hit.id === id && hit.source !== 'text')) &&
          <p className="mt-3 text-xs text-muted">Model interpretation. Check the original image before relying on this answer.</p>}
      </section>}
      <h2 className="font-semibold">Ranked evidence · {evidence.length}</h2>
      {!evidence.length && <p className="text-muted">No matching pages in this PDF.</p>}
      {evidence.map((hit, i) => (
        <button key={hit.id} onClick={() => navigate(hit.page)} aria-pressed={page === hit.page}
          className="panel block w-full p-4 text-left hover:border-brand aria-pressed:border-brand">
          <span className="flex flex-wrap justify-between gap-1 font-semibold">
            <span>#{i + 1} · Page {hit.page}</span>
            <span className="text-muted">{{ text: 'Embedded text', image: 'Page image', ocr: 'Generated OCR' }[hit.source]}</span>
          </span>
          <span className="mt-2 block wrap-anywhere whitespace-pre-wrap text-muted">
            {hit.text || 'Open the source image to inspect this evidence.'}
          </span>
        </button>
      ))}
    </div>
  )
}

export function Reader({ doc, close }: { doc: DocumentSummary, close: () => void }) {
  const [page, setPage] = useState(1)
  const [method, setMethod] = useState('bm25')
  const [mode, setMode] = useState('extract')
  const [enabled, setEnabled] = useState(false)
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<Result>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const active = useRef<AbortController | null>(null)

  useEffect(() => {
    localModelsEnabled().then(setEnabled).catch(() => setEnabled(false))
    return () => active.current?.abort()
  }, [])

  function navigate(number: number) {
    setPage(number)
    if (window.innerWidth < 1024) {
      requestAnimationFrame(() => document.getElementById('preview')?.scrollIntoView())
    }
  }

  async function run() {
    setBusy(true)
    setError('')
    setResult(undefined)
    active.current = new AbortController()
    try {
      const response = await query(doc, question.trim(), method, mode, active.current.signal)
      setResult(response)
      const cited = response.evidence.find(hit => response.answer?.citations.includes(hit.id))
      setPage(cited?.page ?? response.evidence[0]?.page ?? 1)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Check the API connection.')
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    if (!window.confirm(`Delete ${doc.name} and its stored evidence from Folio?`)) return
    try {
      await removeDocument(doc)
      close()
    } catch {
      setError('Deletion failed. Refresh the library.')
    }
  }

  return (
    <>
      <div className="mb-5 flex items-center gap-4">
        <button className="action panel" onClick={close}><ArrowLeft size={16} /> Library</button>
        <h1 className="min-w-0 truncate text-xl font-semibold">{doc.name}</h1>
        <button className="action ml-auto text-muted hover:text-error" aria-label="Delete PDF"
          disabled={busy} onClick={remove}><Trash2 size={18} /></button>
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="min-w-0">
          <form className="panel space-y-4 p-5" onSubmit={event => { event.preventDefault(); void run() }}>
            <label className="block font-semibold" htmlFor="question">Search this document</label>
            <input id="question" maxLength={500} placeholder="Enter a question or search terms" required
              className="w-full rounded-lg border border-line bg-canvas px-3 py-3 text-sm"
              value={question} disabled={busy} onChange={e => { setQuestion(e.target.value); setResult(undefined) }} />
            <div className="grid gap-3 text-sm sm:grid-cols-2">
              <label>Retrieval
                <select className="field" value={method} disabled={busy}
                  onChange={e => { setMethod(e.target.value); setResult(undefined) }}>
                  {Object.entries(methods).map(([id, label]) =>
                    <option key={id} disabled={id !== 'bm25' && !enabled} value={id}>{label}</option>)}
                </select>
              </label>
              <label>Answer style
                <select className="field" value={mode} disabled={busy}
                  onChange={e => { setMode(e.target.value); setResult(undefined) }}>
                  <option value="extract">Exact excerpt</option>
                  <option value="lookup">Table lookup</option>
                  <option value="none">Evidence only</option>
                  <option disabled={!enabled} value="local">Local · table or Qwen</option>
                </select>
              </label>
            </div>
            <p className="text-xs/5 text-muted">
              {mode === 'lookup' ? 'Ask for a named row and measurement, such as “Burst interval”. Requires a two-column table with a unit in the header.'
                : enabled ? 'Local answers check simple tables before using Ollama. Verify the cited pages.'
                : 'Local models are off. Use keywords for exact excerpts.'}
            </p>
            <button className="action primary w-full disabled:opacity-60" disabled={busy || !question.trim()}>
              <Search size={16} /> {busy ? 'Searching…' : 'Search PDF'}
            </button>
          </form>
          {error && <p className="mt-4 text-error" role="alert">{error}</p>}
          {result && <Findings result={result} page={page} navigate={navigate} />}
        </div>
        <Preview key={page} doc={doc} page={page} navigate={navigate} />
      </div>
    </>
  )
}
