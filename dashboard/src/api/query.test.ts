import { expect, it } from 'vitest'
import { validateResult } from './query'

const doc = { id: 'doc_' + 'a'.repeat(64), name: 'guide.pdf', pages: 2, chunks: 1, warnings: {} }
const hit = { id: doc.id + ':p1:text:0-5', page: 1, source: 'text', text: 'Guide' }
const result = { document_id: doc.id, evidence: [hit],
  answer: { status: 'supported', text: 'Guide', citations: [hit.id] } }

it('only accepts evidence for the selected document and retrieved citations', () => {
  expect(validateResult(result, doc)).toEqual(result)
  expect(() => validateResult({ ...result, document_id: 'other' }, doc)).toThrow()
  expect(() => validateResult({ ...result, evidence: [{ ...hit, page: 3 }] }, doc)).toThrow()
  expect(() => validateResult({ ...result, evidence: [] }, doc)).toThrow()
})
