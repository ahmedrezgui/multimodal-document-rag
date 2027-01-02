import type { Result } from './api/query'

export function Inspector({ result }: { result: Result }) {
  const trace = result.trace
  if (!trace) return null
  const stages = [
    ['Prepare', trace.prepare_ms], ['Rank', trace.rank_ms], ['Answer', trace.answer_ms],
  ] as const
  const total = stages.reduce((sum, [, time]) => sum + time, 0)
  return (
    <details className="panel mt-4 p-4 text-sm">
      <summary className="cursor-pointer font-semibold">Retrieval inspector · {total.toFixed(2)} ms</summary>
      <p className="mt-3 text-xs/5 text-muted">
        {trace.spans} indexed spans · {trace.pages} PDF pages · {trace.tokens} model tokens
      </p>
      {stages.map(([label, time]) => (
        <div key={label} className="mt-3 grid grid-cols-[4rem_1fr_6rem] items-center text-xs">
          {label}
          <div className="h-2 rounded-full bg-canvas">
            <div className="h-full rounded-full bg-brand" style={{ width: `${total ? time / total * 100 : 0}%` }} />
          </div>
          <span className="text-right tabular-nums">{time.toFixed(2)} ms</span>
        </div>
      ))}
      <p className="mt-4 text-xs/5 text-muted">Server timings exclude network and preview rendering.
        Scores belong to each retrieval method. Rerankers retain the original scores.</p>
      {result.evidence.map(hit => <div key={hit.id} className="mt-2 flex justify-between text-xs">
        Page {hit.page}<span className="tabular-nums">{hit.score?.toFixed(5)}</span>
      </div>)}
    </details>
  )
}
