import { useEffect, useRef, useState } from 'react'
import { FileText, Files, RefreshCw, Upload } from 'lucide-react'
import { explainWarning, recentDocuments, upload, type DocumentSummary } from './api/documents'

type Props = { open?: (doc: DocumentSummary) => void }

function DocumentRow({ doc, open }: { doc: DocumentSummary } & Props) {
  const warnings = Object.entries(doc.warnings)
  return (
    <li className="flex flex-wrap items-start gap-3 p-5 sm:px-6">
      <FileText className="mt-1 text-brand" size={20} />
      <div className="min-w-0 flex-1 text-sm">
        <h3 className="font-semibold wrap-anywhere">{doc.name}</h3>
        <p className="mt-1 text-muted">
          {doc.pages} {doc.pages === 1 ? 'page' : 'pages'} · {doc.chunks} text {doc.chunks === 1 ? 'chunk' : 'chunks'}
        </p>
        <details className="mt-2">
          <summary className="cursor-pointer font-medium text-brand">
            {warnings.length ? `Review ${warnings.length} page${warnings.length > 1 ? 's' : ''}` : 'Document details'}
          </summary>
          {warnings.map(([page, code]) => (
            <p key={page} className="mt-2">Page {page} · {explainWarning(code)}</p>
          ))}
          <p className="mt-2 text-xs text-muted">Document ID</p>
          <code className="select-all text-xs wrap-anywhere text-muted">{doc.id}</code>
        </details>
      </div>
      {open && <button className="action border border-line text-brand hover:bg-tint"
        onClick={() => open(doc)}>Open PDF</button>}
    </li>
  )
}

export function Library({ open }: Props) {
  const [documents, setDocuments] = useState<DocumentSummary[]>([])
  const [refresh, setRefresh] = useState(0)
  const [state, setState] = useState<'loading' | 'ready' | 'failed' | 'uploading'>('loading')
  const [error, setError] = useState('')
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const controller = new AbortController()
    recentDocuments(controller.signal).then(items => {
      if (!controller.signal.aborted) {
        setDocuments(items)
        setState('ready')
      }
    }).catch(() => {
      if (!controller.signal.aborted) setState('failed')
    })
    return () => controller.abort()
  }, [refresh])

  async function importFile(file: File) {
    setState('uploading')
    setError('')
    try {
      const doc = await upload(file)
      setDocuments(current => [doc, ...current.filter(d => d.id !== doc.id)].slice(0, 50))
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Import failed.')
    } finally {
      setState('ready')
    }
  }

  function reload() {
    setState('loading')
    setError('')
    setRefresh(current => current + 1)
  }

  const busy = state === 'uploading'
  const importButton = (
    <button className="action primary disabled:opacity-70" disabled={busy}
      onClick={() => input.current?.click()}>
      <Upload size={17} /> {busy ? 'Importing…' : 'Import PDF'}
    </button>
  )

  return (
    <section className="panel flex min-w-0 flex-col" aria-labelledby="library">
      <div className="flex flex-wrap items-center gap-2.5 border-b border-line px-5 py-3 sm:px-6">
        <Files size={20} className="text-brand" />
        <h2 id="library" className="font-semibold">Document library</h2>
        {(state === 'ready' || busy) &&
          <span className="rounded-md bg-canvas px-2 py-0.5 text-xs font-semibold text-muted">
            {documents.length === 50 ? 'Latest 50' : documents.length}
          </span>}
        <button aria-label="Refresh library" onClick={reload} disabled={busy || state === 'loading'}
          className="ml-auto grid size-10 place-items-center rounded-lg text-muted hover:bg-canvas">
          <RefreshCw size={16} />
        </button>
      </div>
      <input hidden ref={input} type="file" aria-label="Choose PDF" accept=".pdf,application/pdf"
        onChange={event => {
          const file = event.target.files?.[0]
          event.target.value = ''
          if (file) void importFile(file)
        }} />
      {error && <p role="alert" className="bg-negative px-5 py-3 text-sm text-error">{error}</p>}
      {state === 'loading' ? <p className="p-6 text-muted">Loading library…</p>
        : state === 'failed' ? (
          <div className="m-auto p-6 text-center">
            <p role="alert">Library unavailable. Check the API connection.</p>
            <button className="action primary mt-4" onClick={reload}>Retry library</button>
          </div>
        ) : documents.length ? (
          <>
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-3">
              <span className="text-sm text-muted">Recent imports</span>
              {importButton}
            </div>
            <ul aria-live="polite" className="divide-y divide-line">
              {documents.map(doc => <DocumentRow key={doc.id} doc={doc} open={open} />)}
            </ul>
          </>
        ) : (
          <div className="flex min-h-100 grow flex-col items-center justify-center px-6 py-7 text-center">
            <img src="/library.svg" alt="" width="252" height="161" className="mb-4" />
            <h3 className="text-xl font-semibold tracking-tight">No documents yet</h3>
            <p className="mt-2 mb-5 text-sm/6 text-muted">Import a technical PDF up to 8 MiB and 100 pages.</p>
            {importButton}
            <a href="#guide" className="mt-4 text-sm font-medium text-brand hover:underline">View workspace guide</a>
          </div>
        )}
    </section>
  )
}
