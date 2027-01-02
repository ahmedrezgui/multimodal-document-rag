import { expect, it } from 'vitest'
import { validateResult } from './query'
import { validateRegions } from './regions'

const doc = { id: 'doc_' + 'a'.repeat(64), name: 'guide.pdf', pages: 2, chunks: 1, warnings: {} }
const hit = { id: doc.id + ':p1:text:0-5', page: 1, source: 'text', text: 'Guide' }
const result = { document_id: doc.id, evidence: [hit],
  answer: { status: 'supported', text: 'Guide', citations: [hit.id] } }

it('only accepts evidence for the selected document and retrieved citations', () => {
  expect(validateResult(result, doc)).toEqual(result)
  expect(() => validateResult({ ...result, document_id: 'other' }, doc)).toThrow()
  expect(() => validateResult({ ...result, evidence: [{ ...hit, page: 3 }] }, doc)).toThrow()
  expect(() => validateResult({ ...result, evidence: [] }, doc)).toThrow()
  const claims = [{ text: 'Guide', citations: ['unknown'] }]
  expect(() => validateResult({ ...result, answer: { ...result.answer, claims } }, doc)).toThrow()
  expect(() => validateResult({ ...result, trace: { pages: 3 } }, doc)).toThrow()
})

it('accepts only normalized rectangles on the preview', () => {
  const match = { kind: 'match', left: 0, top: 0, right: 1, bottom: 0.5 }
  expect(validateRegions([match])).toEqual([match])
  for (const change of [{ kind: 'label' }, { top: 0.8 }, { right: NaN }, { left: -1 }]) {
    expect(() => validateRegions([{ ...match, ...change }])).toThrow()
  }
})
