import { useState } from 'react'
import type { AnalysisResponse } from './types/api'
import { resolveDemoDecision } from './demoResolution.ts'

export function DemoResolution({ data, onApply }: { data: AnalysisResponse; onApply: (value: AnalysisResponse) => void }) {
  const [question, setQuestion] = useState('')
  const [requirement, setRequirement] = useState('')
  const [answer, setAnswer] = useState('')
  const [attested, setAttested] = useState(false)
  const [revisionAccepted, setRevisionAccepted] = useState(false)
  const [error, setError] = useState('')
  const answers = data.clarification_history.filter(a => a.question_id === question)
  const selectedRequirement = data.requirements.find(r => r.id === requirement)
  const revising = selectedRequirement?.status === 'confirmed'
  function resolve() {
    if (!attested) return
    try {
      onApply(resolveDemoDecision(data, question, requirement, answer, revisionAccepted))
      setQuestion(''); setRequirement(''); setAnswer(''); setAttested(false); setRevisionAccepted(false); setError('')
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not update the demo.') }
  }
  return <section className="dashboard-section"><h2>Manual demo resolution</h2><p>For this demo only, explicitly match a recorded answer to a requirement. The answer is copied exactly; no AI verifies the interpretation. Revisions to confirmed requirements require a separate acknowledgment. Earlier notes and the editable brief may need manual updates.</p>
    <div className="filter-row"><label>Open question<select value={question} onChange={e => { setQuestion(e.target.value); setAnswer(''); setAttested(false); setRevisionAccepted(false) }}><option value="">Choose a question</option>{data.clarification_questions.map(q => <option key={q.id} value={q.id}>{q.question}</option>)}</select></label>
      <label>Requirement to update<select value={requirement} onChange={e => { setRequirement(e.target.value); setAttested(false); setRevisionAccepted(false) }}><option value="">Choose a requirement</option>{data.requirements.map(r => <option key={r.id} value={r.id}>{r.description} ({r.status})</option>)}</select></label>
      <label>Recorded answer<select value={answer} onChange={e => { setAnswer(e.target.value); setAttested(false) }}><option value="">Choose an answer</option>{answers.map(a => <option key={a.id} value={a.id}>{a.answer}</option>)}</select></label></div>
    <label><input type="checkbox" checked={attested} onChange={e => setAttested(e.target.checked)} /> I reviewed this exact answer and explicitly confirm that it resolves the selected requirement in this demo.</label>
    {revising && <div><p>This updates a previously confirmed requirement. Earlier evidence remains available; review any contradiction with the client.</p><label><input type="checkbox" checked={revisionAccepted} onChange={e => setRevisionAccepted(e.target.checked)} /> I explicitly intend to revise this previously confirmed requirement.</label></div>}
    <div><button className="button secondary" disabled={!question || !requirement || !answer || !attested || (revising && !revisionAccepted)} onClick={resolve}>Resolve selected demo decision</button></div>
    {error && <p role="alert">{error}</p>}
  </section>
}
