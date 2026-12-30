import { useEffect, useState } from 'react'
import {
  ArrowLeft, ArrowRight, BookOpen, Files, LayoutGrid, Monitor, Moon, ShieldCheck, Sun,
} from 'lucide-react'
import { Connection } from './Connection'

function Header({ guide }: { guide: boolean }) {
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
        <nav aria-label="Main" className="order-last flex h-12 w-full gap-7 md:order-none md:h-full md:w-auto">
          <a href="#workspace" aria-current={!guide ? 'page' : undefined} className="tab">
            <LayoutGrid size={17} /> Workspace
          </a>
          <a href="#guide" aria-current={guide ? 'page' : undefined} className="tab">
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

function Library() {
  return (
    <section className="panel flex flex-col" aria-labelledby="library">
      <div className="flex items-center gap-2.5 border-b border-line px-6 py-5">
        <Files size={20} className="text-brand" />
        <h2 id="library" className="font-semibold">Document library</h2>
        <span className="rounded-md bg-canvas px-2 py-0.5 text-xs font-semibold text-muted">0</span>
      </div>
      <div className="flex min-h-100 grow flex-col items-center justify-center px-6 pt-6 pb-10 text-center">
        <img src="/library.svg" alt="" width="274" height="175" className="mb-4" />
        <h3 className="text-xl font-semibold tracking-tight">No documents yet</h3>
        <p className="mt-2 max-w-85 text-sm/6 text-muted">
          Your technical PDFs will appear here. Document import is unavailable in this version.
        </p>
        <a href="#guide" className="action primary mt-6">
          View workspace guide <ArrowRight size={17} />
        </a>
      </div>
    </section>
  )
}

function Workspace() {
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_21rem]">
      <Library />
      <aside className="flex flex-col gap-5">
        <Connection />
        <section className="flex gap-3 rounded-2xl border border-brand/15 bg-tint p-6">
          <ShieldCheck size={21} className="text-brand" />
          <div>
            <h2 className="font-semibold">Local workspace</h2>
            <p className="mt-1.5 text-sm/6 text-muted">
              This version runs on your machine. It doesn’t store PDFs or call external AI services.
            </p>
          </div>
        </section>
      </aside>
    </div>
  )
}

function Guide() {
  return (
    <section className="panel max-w-3xl space-y-5 p-6 text-sm/6 text-muted sm:p-9">
      <h2 className="text-lg font-semibold text-ink">What can I do here?</h2>
      <p>
        Folio is a local workspace for technical PDFs. The library is empty by design.
        Import, search and question answering aren’t available in this version.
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

export function App() {
  const [guide, setGuide] = useState(() => window.location.hash === '#guide')

  useEffect(() => {
    function navigate() {
      setGuide(window.location.hash === '#guide')
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])

  return (
    <div className="min-h-dvh bg-canvas text-ink">
      <Header guide={guide} />
      <main className="shell py-8 sm:py-12">
        <h1 className="mb-7 text-3xl font-semibold tracking-tight sm:text-[2rem]">
          {guide ? 'Workspace guide' : 'Document workspace'}
        </h1>
        {guide ? <Guide /> : <Workspace />}
      </main>
    </div>
  )
}
