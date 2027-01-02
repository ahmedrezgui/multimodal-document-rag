import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ChevronLeft, ChevronRight, FileText, Search, Trash2, ZoomIn, ZoomOut } from 'lucide-react'
import { explainWarning, type DocumentSummary } from './api/documents'
import { methods, query, removeDocument, type Result } from './api/query'

import { regions, type Region } from './api/regions'
import { Inspector } from './Inspector'

function Preview({ doc, page, navigate, question }: {
  doc: DocumentSummary, page: number, navigate: (page: number) => void, question: string
}) {
  const [zoom, setZoom] = useState(false)
  const [failed, setFailed] = useState(false)
  const warning = doc.warnings[page]
  const [overlay, setOverlay] = useState<{ question: string, boxes: Region[] }>()
  const boxes = overlay?.question === question ? overlay.boxes : undefined
  const [loading, setLoading] = useState(false)
  const [regionError, setRegionError] = useState(false)
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])
  async function show() {
    if (boxes) return setOverlay(undefined)
    active.current = new AbortController()
    setLoading(true)
    setRegionError(false)
    try {
      setOverlay({ question, boxes: await regions(doc, page, question, active.current.signal) })
    } catch {
      setRegionError(true)
    } finally {
      setLoading(false)
    }
  }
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
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2 text-xs">
        <button onClick={show} disabled={loading} aria-pressed={!!boxes} className="py-2 font-semibold text-brand">
          {loading ? 'Locating…' : boxes ? 'Hide regions' : 'Show regions'}
        </button>
        <span className="text-muted" aria-live="polite">{regionError ? 'Unavailable. Retry shortly.' :
          boxes ? `Words · ${boxes.filter(b => b.kind === 'match').length}   Images · ${boxes.filter(b => b.kind === 'image').length}`
            : question ? 'Search words and embedded images' : 'Embedded images'}</span>
      </div>
      <div className="max-h-[70vh] overflow-auto bg-slate-200 p-4">
        {failed ? <button className="action primary" onClick={() => setFailed(false)}>Retry page</button>
          : <div className={`relative bg-white shadow-md ${zoom ? 'w-[165%]' : 'w-full'}`}>
            <img src={`/api/documents/${doc.id}/pages/${page}`} onError={() => setFailed(true)}
              alt={`${doc.name}, page ${page}`} className="block w-full" />
            {boxes?.map((box, i) => <span key={i} aria-hidden="true" data-region={box.kind}
              className={`pointer-events-none absolute ${box.kind === 'image' ? 'border-2 border-blue-600' : 'bg-amber-300/60 outline-2 outline-amber-500 mix-blend-multiply'}`}
              style={{ left: `${box.left * 100}%`, top: `${box.top * 100}%`,
                width: `${(box.right - box.left) * 100}%`, height: `${(box.bottom - box.top) * 100}%` }} />)}
          </div>}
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
        {answer.claims?.length ? answer.claims.map((claim, i) => (
          <div key={i} className="mt-3 flex flex-wrap items-center gap-2">
            <span dir="auto" className="mr-auto text-base wrap-anywhere">{claim.text}</span>
            {claim.citations.map(id => {
              const hit = evidence.find(item => item.id === id)!
              return <button key={id} className="rounded-md bg-surface px-2 py-1 text-xs font-semibold text-brand"
                onClick={() => navigate(hit.page)}>Page {hit.page}</button>
            })}
          </div>
        )) : <p dir="auto" className="wrap-anywhere text-base">{answer.status === 'supported' ? answer.text :
          answer.status === 'conflicting' ? 'Sources disagree. Check the cited pages.' :
          'Insufficient evidence for an answer. Try a more specific question.'}</p>}
        {!answer.claims?.length && answer.citations.map(id => {
          const hit = evidence.find(item => item.id === id)!
          return <button key={id} onClick={() => navigate(hit.page)}
            className="mt-3 mr-2 rounded-lg border border-brand/25 bg-surface px-3 py-1.5 font-semibold text-brand">
            Cite · Page {hit.page}
          </button>
        })}
        {answer.citations.some(id => evidence.some(hit => hit.id === id && hit.source !== 'text')) &&
          <p className="mt-3 text-xs text-muted">Model interpretation. Check the original image before relying on this answer.</p>}
      </section>}
      <Inspector result={result} />
      <h2 className="font-semibold">Ranked evidence · {evidence.length}</h2>
      {!evidence.length && <p className="text-muted">No matching pages in this PDF.</p>}
      {evidence.map((hit, i) => (
        <button key={hit.id} onClick={() => navigate(hit.page)} aria-pressed={page === hit.page}
          className="panel block w-full p-4 text-left hover:border-brand aria-pressed:border-brand">
          <span className="flex flex-wrap justify-between gap-1 font-semibold">
            <span>#{i + 1} · Page {hit.page}</span>
            <span className="text-muted">{{ text: 'Embedded text', image: 'Page image', ocr: 'Generated OCR' }[hit.source]}</span>
          </span>
          <span dir="auto" className="mt-2 block text-start wrap-anywhere whitespace-pre-wrap text-muted">
            {hit.text || 'Open the source image to inspect this evidence.'}
          </span>
        </button>
      ))}
    </div>
  )
}

export function Reader({ doc, close, initialPage = 1, options }: {
  doc: DocumentSummary, close: () => void, initialPage?: number
  options: { readOnly: boolean, localModels: boolean }
}) {
  const [page, setPage] = useState(initialPage)
  const [depth, setDepth] = useState(3)
  const [method, setMethod] = useState('bm25')
  const [mode, setMode] = useState('extract')
  const enabled = options.localModels
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<Result>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const active = useRef<AbortController | null>(null)

  useEffect(() => {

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
      const response = await query(doc, question.trim(), method, mode, active.current.signal, depth)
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
        {options.readOnly ? <span className="ml-auto text-sm text-muted">Read-only</span> :
          <button className="action ml-auto text-muted hover:text-error" aria-label="Delete PDF"
            disabled={busy} onClick={remove}><Trash2 size={18} /></button>}
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="min-w-0">
          <form className="panel space-y-4 p-5" onSubmit={event => { event.preventDefault(); void run() }}>
            <label className="block font-semibold" htmlFor="question">Search this document</label>
            <input id="question" dir="auto" maxLength={500} placeholder="Enter a question or search terms" required
              className="w-full rounded-lg border border-line bg-canvas px-3 py-3 text-sm"
              value={question} disabled={busy} onChange={e => { setQuestion(e.target.value); setResult(undefined) }} />
            <div className="grid gap-3 text-sm sm:grid-cols-2">
              <label>Retrieval
                <select className="field" value={method} disabled={busy}
                  onChange={e => { setMethod(e.target.value); setResult(undefined) }}>
                  {Object.entries(methods).map(([id, label]) =>
                    <option key={id} disabled={!['bm25', 'lines', 'coverage'].includes(id) && !enabled} value={id}>{label}</option>)}
                </select>
              </label>
              <label>Answer style
                <select className="field" value={mode} disabled={busy}
                  onChange={e => { setMode(e.target.value); setResult(undefined) }}>
                  <option value="extract">Exact excerpt</option>
                  <option value="lookup">Table lookup</option>
                  <option value="linked">Linked answers</option>
                  <option value="none">Evidence only</option>
                  <option disabled={!enabled} value="local">Local · table or Qwen</option>
                </select>
              </label>
            </div>
            <label className="flex items-center justify-between gap-2 text-sm">Result limit
              <select value={depth} disabled={busy} className="rounded-lg border border-line bg-surface px-3 py-2"
                onChange={e => { setDepth(Number(e.target.value)); setResult(undefined) }}>
                {[1, 2, 3, 5, 10].map(k => <option key={k} value={k}>{k} {k === 1 ? 'page' : 'pages'}</option>)}
              </select>
            </label>
            <p className="text-xs/5 text-muted">
              {mode === 'linked' ? 'Separate two or three questions with a semicolon. Each needs support in the first three results.'
                : mode === 'lookup' ? 'Ask for a named row and measurement, such as “Burst interval”. Requires a two-column table with a unit in the header.'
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
        <Preview key={page} doc={doc} page={page} navigate={navigate}
          question={result ? question : ''} />
      </div>
    </>
  )
}
