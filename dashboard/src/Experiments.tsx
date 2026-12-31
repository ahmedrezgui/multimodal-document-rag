import { useState } from 'react'
import report from './results.json'
import hardware from './hardware.json'
import { methods } from './api/query'

const percent = (value: number) => `${Number((value * 100).toFixed(2))}%`

export function Experiments() {
  const [split, setSplit] = useState('held-out')
  const [dataset, setDataset] = useState('v1')
  const [language, setLanguage] = useState('en')
  const board = dataset === 'hardware'
  const run = board ? hardware : report
  const rows = board ? hardware.summary.filter(row => row.query_language === language)
    : report.summary.filter(row => row.split === split)
  const sample = rows[0]!
  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-semibold tracking-tight">Retrieval experiments</h1>
        <div className="flex flex-wrap gap-4">
          <label className="flex flex-wrap items-center gap-3 text-sm font-medium">
            Benchmark
            <select value={dataset} onChange={event => setDataset(event.target.value)}
              className="rounded-lg border border-line bg-surface p-3">
              <option value="v1">Recorders · v1</option>
              <option value="hardware">Hardware · v2</option>
            </select>
          </label>
          {board ? <label className="flex flex-wrap items-center gap-3 text-sm font-medium">
            Query language
            <select value={language} onChange={event => setLanguage(event.target.value)}
              className="rounded-lg border border-line bg-surface p-3">
              <option value="en">English</option>
              <option value="fr">French</option>
              <option value="ar">Arabic</option>
            </select>
          </label> : <label className="flex items-center gap-3 text-sm font-medium">
            Split
            <select value={split} onChange={event => setSplit(event.target.value)}
              className="rounded-lg border border-line bg-surface p-3">
              <option value="development">Atlas · English</option>
              <option value="held-out">Orion · French</option>
            </select>
          </label>}
        </div>
      </div>
      <section className="panel min-w-0 p-5 sm:p-7">
        <h2 className="text-lg font-semibold">{board ? 'Arduino UNO R3 · multilingual queries' : 'Synthetic recorder corpus · v1'}</h2>
        <p className="mt-2 text-sm/6 text-muted">
          {sample.answerable} answerable questions for page relevance · {sample.queries} timed queries · {sample.split} split
        </p>
        <div className="mt-6 overflow-x-auto" tabIndex={0} aria-label="Retrieval results">
          <table className="w-full text-right text-sm whitespace-nowrap tabular-nums">
            <thead className="bg-canvas text-muted">
              <tr>{['Method', 'Recall@1', 'Recall@2', 'MRR@2', 'nDCG@2', 'Median', 'p95'].map(title =>
                <th key={title} className="px-3 py-4 font-medium first:text-left">{title}</th>)}</tr>
            </thead>
            <tbody>{rows.map(row => (
              <tr key={row.method} className="border-b border-line">
                <th scope="row" className="px-3 py-5 text-left font-medium">
                  {methods[row.method as keyof typeof methods]}
                </th>
                {[row.recall1, row.recall2, row.mrr2, row.ndcg2].map((value, i) =>
                  <td className="px-3" key={i}>{percent(value)}</td>)}
                <td className="px-3">{row.p50_ms.toFixed(2)} ms</td>
                <td className="px-3">{row.p95_ms.toFixed(2)} ms</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <p className="mt-5 text-sm/6 text-muted">
          {board ? 'The same ten questions were asked in three languages against one English pinout. Shared pin names can help retrieval across languages.'
            : 'Each split contains one three-page PDF. The two PDFs share a template. Use these results to check the pipeline.'}
          {' '}With this sample size, p95 is the slowest query. Times exclude indexing and answer generation.
        </p>
        <p className="mt-3 text-xs text-muted">Recorded {run.utc.slice(0, 10)} UTC · {run.os} · commit {run.commit.slice(0, 7)}</p>
      </section>
    </>
  )
}
