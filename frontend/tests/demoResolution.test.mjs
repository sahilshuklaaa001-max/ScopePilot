import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolveDemoDecision } from '../src/demoResolution.ts'

const sample = JSON.parse(readFileSync(new URL('../../docs/sample-response.json', import.meta.url), 'utf8'))

test('manual resolution preserves sources, other requirements and graph paths', () => {
  const input = structuredClone(sample)
  input.clarification_history = [{ id: 'answer-1', question_id: 'question-payment', answer: 'Online payments are required.' }]
  const original = structuredClone(input)
  const result = resolveDemoDecision(input, 'question-payment', 'req-payment', 'answer-1')
  assert.deepEqual(input, original)
  assert.equal(result.original_request, input.original_request)
  assert.deepEqual(result.clarification_history, input.clarification_history)
  assert.deepEqual(result.requirements.find(r => r.id === 'req-booking'), input.requirements.find(r => r.id === 'req-booking'))
  const payment = result.requirements.find(r => r.id === 'req-payment')
  assert.equal(payment.status, 'confirmed')
  assert.equal(payment.description, 'Online payments are required.')
  assert.equal(payment.evidence[0].quote, 'We may want online payments.')
  assert.equal(payment.evidence[1].quote, 'Online payments are required.')
  assert.equal(result.clarification_questions.length, 1)
  assert.equal(result.clarification_questions[0].priority, 5)
  assert.ok(result.dependency_graph.edges.some(e => e.id === 'edge-cancellation-refund'))
  assert.ok(result.warnings.some(w => w.includes('No AI verified')))
})

test('only an explicit matching answer may resolve an unresolved requirement', () => {
  const input = structuredClone(sample)
  input.clarification_history = [{ id: 'answer-1', question_id: 'question-payment', answer: 'No online payment.' }]
  assert.throws(() => resolveDemoDecision(input, 'question-cancellation', 'req-cancellation', 'answer-1'))
  assert.throws(() => resolveDemoDecision(input, 'question-payment', 'req-booking', 'answer-1'))
  assert.throws(() => resolveDemoDecision(input, 'question-payment', 'req-payment', 'missing'))
})

test('a missing requirement can be manually resolved with exact recorded evidence', () => {
  const input = structuredClone(sample)
  input.clarification_history = [{ id: 'answer-2', question_id: 'question-cancellation', answer: 'Cancellation is allowed 24 hours before class.' }]
  const result = resolveDemoDecision(input, 'question-cancellation', 'req-cancellation', 'answer-2')
  const requirement = result.requirements.find(r => r.id === 'req-cancellation')
  assert.equal(requirement.status, 'confirmed')
  assert.deepEqual(requirement.evidence, [{ source_type: 'clarification', source_id: 'answer-2', quote: 'Cancellation is allowed 24 hours before class.' }])
  assert.equal(result.clarification_questions[0].priority, 9)
})

test('revision of confirmed scope requires explicit authorization and preserves prior evidence', () => {
  const input = structuredClone(sample)
  input.clarification_history = [{ id: 'answer-1', question_id: 'question-payment', answer: 'No online payment is needed.' }]
  assert.throws(() => resolveDemoDecision(input, 'question-payment', 'req-booking', 'answer-1'))
  const result = resolveDemoDecision(input, 'question-payment', 'req-booking', 'answer-1', true)
  const requirement = result.requirements.find(r => r.id === 'req-booking')
  assert.equal(requirement.description, 'No online payment is needed.')
  assert.equal(requirement.evidence.length, 2)
  assert.ok(result.warnings.some(w => w.includes('potential contradictions')))
})
