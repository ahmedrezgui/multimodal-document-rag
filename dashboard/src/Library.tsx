import { useEffect, useRef, useState } from 'react'
import { FileText, Files, RefreshCw, Upload } from 'lucide-react'
import { explainWarning, recentDocuments, upload, type DocumentSummary } from './api/documents'

import { Collection } from './Collection'

type Props = { open?: (doc: DocumentSummary, page?: number) => void }

function DocumentRow({ doc, open, selected, onSelect, disabled }: {
  doc: DocumentSummary, selected: boolean, onSelect?: () => void, disabled: boolean
} & Props) {
  const warnings = Object.entries(doc.warnings)
  return (
    <li className="flex flex-wrap items-start gap-3 p-5 sm:px-6">
      {onSelect && <input type="checkbox" className="mt-1 size-5 accent-blue-600"
        checked={selected} onChange={onSelect} disabled={disabled} aria-label={`Select ${doc.name}`} />}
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
        onClick={() => open(doc, 1)}>Open PDF</button>}
    </li>
  )
}

export function Library({ open, readOnly = false }: Props & { readOnly?: boolean }) {
  const [documents, setDocuments] = useState<DocumentSummary[]>([])
  const [refresh, setRefresh] = useState(0)
  const [state, setState] = useState<'loading' | 'ready' | 'failed' | 'uploading'>('loading')
  const [error, setError] = useState('')
  const input = useRef<HTMLInputElement>(null)
  const [selection, setSelection] = useState<string[]>([])
  const [progress, setProgress] = useState('')
  const selected = documents.filter(d => selection.includes(d.id))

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

  async function importFiles(files: File[]) {
    if (readOnly || !files.length || state !== 'ready') return
    if (files.length > 5) return setError('Select up to five PDFs per batch.')
    setSelection([])
    setState('uploading')
    setError('')
    const failures = []
    for (const [index, file] of files.entries()) {
      setProgress(files.length > 1 ? `Importing ${index + 1} of ${files.length}` : 'Importing…')
      try {
        const doc = await upload(file)
        setDocuments(current => [doc, ...current.filter(d => d.id !== doc.id)].slice(0, 50))
      } catch (error) {
        const message = error instanceof Error ? error.message : 'Import failed.'
        failures.push(files.length > 1 ? `${file.name} — ${message}` : message)
      }
    }
    setError(failures.join(' · '))
    setState('ready')
  }

  function reload() {
    setSelection([])
    setState('loading')
    setError('')
    setRefresh(current => current + 1)
  }

  const busy = state === 'uploading'
  const importButton = readOnly ? <span className="text-sm font-medium text-muted">Read-only</span> : (
    <button className="action primary disabled:opacity-70" disabled={busy}
      onClick={() => input.current?.click()}>
      <Upload size={17} /> {busy ? progress : 'Import PDF'}
    </button>
  )

  return (
    <section className="panel flex min-w-0 flex-col" aria-labelledby="library"
      onDragOver={e => e.preventDefault()} onDrop={e => {
        e.preventDefault()
        void importFiles(Array.from(e.dataTransfer.files))
      }}>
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
      <input hidden multiple ref={input} type="file" aria-label="Choose PDF" accept=".pdf,application/pdf"
        onChange={event => {
          const files = Array.from(event.target.files ?? [])
          event.target.value = ''
          void importFiles(files)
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
              <span className="text-sm text-muted">{documents.length > 1 ? 'Select 2–5 PDFs to search together' : 'Recent imports'}</span>
              {importButton}
            </div>
            {selected.length >= 2 && open && <Collection key={selection.join()} docs={selected} open={open} />}
            <ul aria-live="polite" className="divide-y divide-line">
              {documents.map(doc => <DocumentRow key={doc.id} doc={doc} open={busy ? undefined : open}
                selected={selection.includes(doc.id)} disabled={busy || (selection.length >= 5 && !selection.includes(doc.id))}
                onSelect={documents.length < 2 ? undefined : () => setSelection(ids => ids.includes(doc.id)
                  ? ids.filter(id => id !== doc.id) : [...ids, doc.id])} />)}
            </ul>
          </>
        ) : (
          <div className="flex min-h-100 grow flex-col items-center justify-center px-6 py-7 text-center">
            <img src="/library.svg" alt="" width="252" height="161" className="mb-4" />
            <h3 className="text-xl font-semibold tracking-tight">No documents yet</h3>
            {!readOnly && <p className="mt-2 mb-5 text-sm/6 text-muted">Drop up to five PDFs here. Each can contain up to 100 pages and 8 MiB.</p>}
            {importButton}
            <a href="#guide" className="mt-4 text-sm font-medium text-brand hover:underline">View workspace guide</a>
          </div>
        )}
    </section>
  )
}
