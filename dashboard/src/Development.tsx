import { useState } from 'react'
import recorded from './development.json'
import { methods } from './api/query'

const titles = {
  'energy-dev-multilingual': 'Energy · embeddings',
  'hardware-multilingual': 'Hardware · embeddings',
  'energy-dev-coverage': 'Energy · page coverage',
  'energy-dev-listwise': 'Energy · listwise reranking',
}
const languages = { ar: 'Arabic', en: 'English', fr: 'French' }
const percent = (n: number) => `${Number((n * 100).toFixed(2))}%`

export function Development() {
  const [key, setKey] = useState<keyof typeof titles>('energy-dev-multilingual')
  const run = recorded[key]
  const [limit, setLimit] = useState(2)
  return (
    <section className="panel min-w-0 p-5 sm:p-7">
      <div className="flex flex-wrap justify-between gap-3">
        <label className="text-sm font-medium">Development experiment
          <select className="field" value={key} onChange={e => {
            setKey(e.target.value as keyof typeof titles)
            setLimit(2)
          }}>
            {Object.entries(titles).map(([id, title]) => <option key={id} value={id}>{title}</option>)}
          </select>
        </label>
        <label className="text-sm font-medium">Coverage cutoff
          <select className="field" value={limit} onChange={e => setLimit(Number(e.target.value))}>
            {Array.from({ length: run.top_k }, (_, i) => <option key={i} value={i + 1}>Top {i + 1}</option>)}
          </select>
        </label>
      </div>
      <p className="mt-4 max-w-3xl text-sm/6 text-muted">
        {key === 'hardware-multilingual' ? 'The same ten questions were translated into three languages for one English PDF.'
          : 'French and Arabic use different reports. Compare methods within each report.'}
        {' '}Complete sets include every required page. The cutoff changes the counts and bars.
        Recall and median time stay fixed for the recorded run.
      </p>
      {Object.entries(languages).map(([lang, name]) => {
        const rows = run.summary.filter(s => s.language === lang)
        const first = rows[0]
        if (!first) return null
        return <section key={lang} className="mt-7" aria-label={name}>
          <h2 className="font-semibold">{name} <span className="ml-1 text-xs font-normal text-muted">
            {first.answerable} answerable · {first.queries} timed
          </span></h2>
          <div className="mt-3 overflow-x-auto" tabIndex={0} aria-label={`${name} method results`}>
            <table className="w-full text-right text-sm whitespace-nowrap tabular-nums">
              <thead className="bg-canvas text-muted">
                <tr>{['Method', 'Recall@2', `Complete@${limit}`, `Cross-page@${limit}`, 'Median'].map(title =>
                  <th key={title} className="px-3 py-3 font-medium first:text-left">{title}</th>)}</tr>
              </thead>
              <tbody>{rows.map(row => {
                const complete = row.complete[limit - 1]!
                return <tr key={row.method} className="border-b border-line">
                  <th scope="row" className="px-3 py-3 text-left font-medium">{methods[row.method as keyof typeof methods]}</th>
                  <td className="px-3">{percent(row.recall)}</td>
                  <td className="px-3">
                    <div className="flex items-center justify-end gap-3">
                      <div className="h-2 w-24 overflow-hidden rounded-full bg-canvas">
                        <div className="h-full rounded-full bg-brand" style={{ width: percent(complete / row.answerable) }} />
                      </div>
                      <span className="w-14">{complete} / {row.answerable}</span>
                    </div>
                  </td>
                  <td className="px-3">{row.cross[limit - 1]} / {row.cross_total}</td>
                  <td className="px-3">{row.median.toFixed(2)} ms</td>
                </tr>
              })}</tbody>
            </table>
          </div>
        </section>
      })}
      <p className="mt-5 text-xs text-muted">Development only · {run.utc.slice(0, 10)} UTC · {run.os} · commit {run.commit.slice(0, 7)}</p>
    </section>
  )
}
