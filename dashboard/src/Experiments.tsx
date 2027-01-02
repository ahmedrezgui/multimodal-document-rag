import { useState } from 'react'
import { Development } from './Development'
import report from './results.json'
import hardware from './hardware.json'
import energy from './energy.json'
import { methods } from './api/query'

const percent = (value: number) => `${Number((value * 100).toFixed(2))}%`

const energyScopes = {
  en: 'UK Energy Trends · two reports',
  fr: 'SDES · French energy balance',
  ar: 'IRENA · Arabic executive summary',
}

function Coverage({ language }: { language: string }) {
  const entries = energy.coverage.filter(item => item.language === language)
  return (
    <section className="panel mt-5 p-5 sm:p-7">
      <h2 className="text-lg font-semibold">Complete evidence by question type</h2>
      <p className="mt-1 text-sm text-muted">Questions with all required pages among the top two results. Unanswerable questions are excluded.</p>
      <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {entries.map(entry => (
          <div key={entry.kind} className="min-w-0 rounded-xl border border-line p-4">
            <h3 className="mb-3 text-sm font-semibold capitalize">{entry.kind}</h3>
            {entry.results.map(({ method, complete }) => (
              <div key={method} className="mt-2 flex items-center justify-between gap-2 text-xs">
                <span>{methods[method as keyof typeof methods]}</span>
                <span className="font-medium tabular-nums">{complete} / {entry.total}</span>
              </div>
            ))}
          </div>
        ))}
      </div>
    </section>
  )
}

export function Experiments() {
  const [split, setSplit] = useState('held-out')
  const [dataset, setDataset] = useState('v1')
  const [language, setLanguage] = useState('en')
  const [scope, setScope] = useState<keyof typeof energyScopes>('en')
  const board = dataset === 'hardware'
  const reports = dataset === 'energy'
  const batch = scope === 'en' ? energy.test : energy.dev
  const run = reports ? batch : board ? hardware : report
  const rows = reports ? batch.summary.filter(row => row.query_language === scope)
    : board ? hardware.summary.filter(row => row.query_language === language)
      : report.summary.filter(row => row.split === split)
  const sample = rows[0]!
  const headings = ['Method', 'Recall@1', 'Recall@2', 'MRR@2', 'nDCG@2',
    ...(reports ? ['Complete@2'] : []), 'Median', 'p95']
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
              <option value="energy">Energy · v3</option>
              <option value="development">Development runs</option>
            </select>
          </label>
          {dataset === 'development' ? null : reports ? <label className="flex flex-wrap items-center gap-3 text-sm font-medium">
            Report set
            <select value={scope} onChange={event => setScope(event.target.value as keyof typeof energyScopes)}
              className="rounded-lg border border-line bg-surface p-3">
              <option value="en">UK · English</option>
              <option value="fr">SDES · French</option>
              <option value="ar">IRENA · Arabic</option>
            </select>
          </label> : board ? <label className="flex flex-wrap items-center gap-3 text-sm font-medium">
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
      {dataset === 'development' ? <Development /> :
      <section className="panel min-w-0 p-5 sm:p-7">
        <h2 className="text-lg font-semibold">{reports ? energyScopes[scope] :
          board ? 'Arduino UNO R3 · multilingual queries' : 'Synthetic recorder corpus · v1'}</h2>
        <p className="mt-2 text-sm/6 text-muted">
          {sample.answerable} answerable questions for page relevance · {sample.queries} timed queries · {sample.split} split
        </p>
        <div className="mt-6 overflow-x-auto" tabIndex={0} aria-label="Retrieval results">
          <table className="w-full text-right text-sm whitespace-nowrap tabular-nums">
            <thead className="bg-canvas text-muted">
              <tr>{headings.map(title =>
                <th key={title} className="px-3 py-4 font-medium first:text-left">{title}</th>)}</tr>
            </thead>
            <tbody>{rows.map(row => (
              <tr key={row.method} className="border-b border-line">
                <th scope="row" className="px-3 py-5 text-left font-medium">
                  {methods[row.method as keyof typeof methods]}
                </th>
                {[row.recall1, row.recall2, row.mrr2, row.ndcg2].map((value, i) =>
                  <td className="px-3" key={i}>{percent(value)}</td>)}
                {'complete2' in row && typeof row.complete2 === 'number' &&
                  <td className="px-3">{percent(row.complete2)}</td>}
                <td className="px-3">{row.p50_ms.toFixed(2)} ms</td>
                <td className="px-3">{row.p95_ms.toFixed(2)} ms</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <p className="mt-5 text-sm/6 text-muted">
          {reports ? 'Complete@2 requires every supporting page. Each language uses different documents, so results cannot isolate language effects.'
            : board ? 'The same ten questions were asked in three languages against one English pinout. Shared pin names can help retrieval across languages.'
              : 'Each split contains one three-page PDF. The two PDFs share a template. Use these results to check the pipeline.'}
          {!reports && ' With this sample size, p95 is the slowest query.'} Times exclude indexing and answer generation.
        </p>
        <p className="mt-3 text-xs text-muted">Recorded {run.utc.slice(0, 10)} UTC · {run.os} · commit {run.commit.slice(0, 7)}</p>
      </section>}
      {reports && <Coverage language={scope} />}
    </>
  )
}
