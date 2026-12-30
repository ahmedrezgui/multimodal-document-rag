import { useEffect, useState } from 'react'
import { Activity, RefreshCw } from 'lucide-react'
import { getHealth, type Health } from './api/health'

type Check =
  | { state: 'Checking' }
  | { state: 'Connected', health: Health, checkedAt: Date }
  | { state: 'Unavailable', reason: string }

const colors = {
  Checking: 'bg-canvas text-muted',
  Connected: 'bg-positive text-success',
  Unavailable: 'bg-negative text-error',
}

export function Connection() {
  const [check, setCheck] = useState<Check>({ state: 'Checking' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller

    getHealth(signal).then(
      health => {
        if (!signal.aborted) setCheck({ state: 'Connected', health, checkedAt: new Date() })
      },
      (error: Error) => {
        if (!signal.aborted) setCheck({ state: 'Unavailable', reason: error.message })
      },
    )
    return () => controller.abort()
  }, [attempt])

  function retry() {
    setCheck({ state: 'Checking' })
    setAttempt(current => current + 1)
  }

  return (
    <section className="panel flex grow flex-col p-6" aria-labelledby="connection">
      <h2 id="connection" className="flex items-center gap-2.5 font-semibold">
        <Activity className="text-brand" size={20} /> API connection
      </h2>
      <div role="status" className="mt-5 flex grow flex-col text-sm">
        <div className="flex items-center justify-between gap-2 border-b border-line pb-4">
          <span className="font-medium">FastAPI</span>
          <span className={`flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-semibold ${colors[check.state]}`}>
            <span className="size-2 rounded-full bg-current" />
            {check.state}
          </span>
        </div>
        {check.state === 'Connected' && (
          <dl className="mt-4 grid grid-cols-[auto_1fr] gap-3.5 text-muted">
            <dt>Environment</dt>
            <dd className="text-right font-medium text-ink capitalize">{check.health.environment}</dd>
            <dt>API version</dt>
            <dd className="text-right font-medium wrap-anywhere text-ink">v{check.health.version}</dd>
            <dt>Last checked</dt>
            <dd className="text-right font-medium text-ink tabular-nums">
              <time dateTime={check.checkedAt.toISOString()}>{check.checkedAt.toLocaleTimeString()}</time>
            </dd>
          </dl>
        )}
        {check.state === 'Unavailable' && <p className="mt-4 leading-6 text-error">{check.reason}</p>}
      </div>
      <button
        className="action mt-6 border border-line shadow-xs hover:bg-canvas disabled:text-muted"
        disabled={check.state === 'Checking'}
        onClick={retry}
      >
        <RefreshCw size={16} className={check.state === 'Checking' ? 'motion-safe:animate-spin' : ''} />
        {check.state === 'Unavailable' ? 'Retry connection' : 'Check connection'}
      </button>
    </section>
  )
}
