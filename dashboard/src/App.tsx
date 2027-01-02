import { useEffect, useState } from 'react'
import {
  ArrowLeft, BookOpen, ChartColumn, LayoutGrid, Monitor, Moon, ShieldCheck, Sun,
} from 'lucide-react'
import { Library } from './Library'
import { workspaceOptions } from './api/query'
import { Connection } from './Connection'
import { Reader } from './Reader'
import { Experiments } from './Experiments'
import type { DocumentSummary } from './api/documents'

function Header({ view }: { view: string }) {
  const [dark, setDark] = useState(false)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    return () => document.documentElement.classList.remove('dark')
  }, [dark])

  return (
    <header className="border-b border-line bg-surface">
      <div className="shell flex flex-wrap items-center gap-x-10 md:h-18">
        <a href="#workspace" className="flex h-16 items-center gap-2.5 text-2xl font-bold tracking-tight">
          <img src="/folio.svg" alt="" width="34" height="34" />
          Folio
        </a>
        <nav aria-label="Main" className="order-last flex h-12 w-full justify-between max-sm:[&_svg]:hidden md:order-none md:h-full md:w-auto md:gap-6">
          <a href="#workspace" aria-current={view === 'workspace' ? 'page' : undefined} className="tab">
            <LayoutGrid size={17} /> Workspace
          </a>
          <a href="#results" aria-current={view === 'results' ? 'page' : undefined} className="tab">
            <ChartColumn size={17} /> Experiments
          </a>
          <a href="#guide" aria-current={view === 'guide' ? 'page' : undefined} className="tab">
            <BookOpen size={18} /> Guide
          </a>
        </nav>
        <div className="ml-auto flex items-center text-muted">
          <span className="flex items-center gap-2 border-r border-line pr-4 text-sm">
            <Monitor size={17} /> Local
          </span>
          <button
            aria-label={dark ? 'Use light theme' : 'Use dark theme'}
            className="ml-2 grid size-11 place-items-center rounded-lg hover:bg-canvas"
            onClick={() => setDark(!dark)}
          >
            {dark ? <Sun size={20} /> : <Moon size={20} />}
          </button>
        </div>
      </div>
    </header>
  )
}

function Workspace() {
  const [source, setSource] = useState<{ doc: DocumentSummary, page: number }>()
  const [options, setOptions] = useState({ localModels: false, readOnly: false })
  useEffect(() => { workspaceOptions().then(setOptions).catch(() => {}) }, [])
  if (source) return <Reader doc={source.doc} initialPage={source.page} options={options}
    close={() => setSource(undefined)} />
  return (
    <>
    <h1 className="mb-7 text-3xl font-semibold tracking-tight">Document workspace</h1>
    <div className="grid gap-6 lg:grid-cols-[1fr_21rem]">
      <Library readOnly={options.readOnly} open={(doc, page = 1) => setSource({ doc, page })} />
      <aside className="flex flex-col gap-5">
        <Connection />
        <section className="flex gap-3 rounded-2xl border border-brand/15 bg-tint p-6">
          <ShieldCheck size={21} className="text-brand" />
          <div>
            <h2 className="font-semibold">Local workspace</h2>
            <p className="mt-1.5 text-sm/6 text-muted">
              PDFs and text stay on this machine. Optional model features use local Ollama.
            </p>
          </div>
        </section>
      </aside>
    </div>
    </>
  )
}

function Guide() {
  return (
    <section className="panel max-w-3xl space-y-5 p-6 text-sm/6 text-muted sm:p-9">
      <h2 className="text-lg font-semibold text-ink">What can I do here?</h2>
      <p>
        Import an unencrypted technical PDF up to 8 MiB and 100 pages. Folio saves the PDF
        and extracts embedded text locally. Open a PDF to search. Select an evidence card
        or citation to inspect the original page. Exact excerpts require every content word
        on one line. Optional local models support semantic retrieval and generated answers.
      </p>
      <p>
        Select two to five PDFs in the library to search their embedded text together.
        Open a result to jump to its page. Show regions marks matching words and embedded images.
        The retrieval inspector shows server timings. For multiple answers, select Linked answers
        and separate each question with a semicolon.
      </p>
      <p>
        Expand a document to see page warnings and its ID. Image-only pages need visual review.
        Tables can lose their layout. Importing identical bytes refreshes the same record.
      </p>
      <p>
        The library shows the latest 50 imports. Use <code>uv run --locked folio list</code> from
        the project root to see recent IDs. To delete a stored PDF and its extracted text,
        run <code>uv run --locked folio delete DOCUMENT_ID</code> with its full ID and refresh the library.
      </p>
      <h2 className="text-lg font-semibold text-ink">Check the API connection</h2>
      <p>
        The workspace requests <code>/api/health</code> when you open it. Connected means
        the API responded at the time shown. Select Check connection to refresh the result.
      </p>
      <p>
        If the check fails, start the API from the project root, then select Retry connection.
        The dashboard expects the server on port 8000.
      </p>
      <pre className="overflow-auto rounded-lg bg-canvas p-4 text-ink"><code>uv run --locked uvicorn document_intelligence.api:create_app --factory --no-access-log</code></pre>
      <a href="#workspace" className="action primary"><ArrowLeft size={17} /> Back to workspace</a>
    </section>
  )
}

function currentView() {
  const view = window.location.hash.slice(1)
  return ['guide', 'results'].includes(view) ? view : 'workspace'
}

export function App() {
  const [view, setView] = useState(currentView)

  useEffect(() => {
    function navigate() {
      setView(currentView())
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])

  return (
    <div className="min-h-dvh bg-canvas text-ink">
      <Header view={view} />
      <main className="shell py-8 sm:py-12">
        {view === 'guide' ? <><h1 className="mb-7 text-3xl font-semibold tracking-tight">Workspace guide</h1>
          <Guide /></> : view === 'results' ? <Experiments /> : <Workspace />}
      </main>
    </div>
  )
}
