import { useEffect, useRef, useState } from 'react'
import { api } from './services/api'
import { traverse, safeGraph } from './graph'
import type { AnalysisResponse, Answer } from './types/api'
import { changedAnswers } from './clarification'
import { DemoResolution } from './DemoResolvePanel'

export function simulatedClarification(data: AnalysisResponse, answers: Answer[]): AnalysisResponse {
  const warning = 'Demo simulation recorded answers without reanalyzing requirements or resolving decisions.'
  return { ...data, clarification_history: [...data.clarification_history, ...answers], warnings: data.warnings.includes(warning) ? data.warnings : [...data.warnings, warning] }
}
export function ClarifyLoop({ data, demo, onApply, questionLabels }: { data: AnalysisResponse; demo: boolean; onApply: (value: AnalysisResponse) => void; questionLabels: Record<string, string> }) {
  const [drafts, setDrafts] = useState<Record<string,string>>({})
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const active = useRef(true)
  const submitting = useRef(false)
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])
  const questions = [...data.clarification_questions].sort((a,b) => b.priority - a.priority || a.id.localeCompare(b.id))
  const graph = safeGraph(data.dependency_graph)
  const changes = changedAnswers(questions, drafts, data.clarification_history)
  async function apply() {
    if (submitting.current) return
    const answers = changes.map(a => ({ id: `answer-${crypto.randomUUID()}`, ...a }))
    if (!answers.length) { setError('Enter at least one answer before applying clarifications.'); return }
    submitting.current = true; setError(''); setNotice(''); setLoading(true)
    try {
      const next = demo ? simulatedClarification(data, answers) : await api.clarify({ previous_analysis: data, answers })
      if (!active.current) return
      const expected = [...data.clarification_history, ...answers]
      if (next.original_request !== data.original_request || next.clarification_history.length !== expected.length || expected.some((a, i) => { const actual = next.clarification_history[i]; return !actual || actual.id !== a.id || actual.question_id !== a.question_id || actual.answer !== a.answer })) throw new Error('The response did not preserve the original request and clarification history.')
      onApply(next); setDrafts({}); setNotice(demo ? 'Demo answers recorded. No analysis was simulated; decisions remain open.' : 'Clarifications applied.')
    } catch (e) { if (active.current) setError(e instanceof TypeError ? 'Could not reach the analysis service. Check the connection and try again.' : e instanceof Error ? e.message : 'Could not apply clarifications. Please retry.') }
    finally { submitting.current = false; if (active.current) setLoading(false) }
  }
  return <div className="dashboard"><div className="dashboard-heading"><div><div className="eyebrow"><span /> CLARIFICATION WORKSPACE</div><h1>ClarifyLoop<span>.</span></h1><p>Capture client answers and keep the project aligned.</p></div><span className={`badge badge-${demo ? 'amber' : 'teal'}`}>{demo ? 'DEMO SIMULATION' : 'LIVE ANALYSIS'}</span></div>
    <p className="impact-note">{demo ? 'Demo mode records answers without AI analysis. You can explicitly resolve them manually below after review.' : 'Answers are sent with the full previous analysis for an updated response.'}</p>
    {questions.length ? <div className="questions-list">{questions.map(q => { const node = graph.nodes.find(n => n.id === q.decision_node_id && n.type === 'decision'); const path = traverse(graph, q.decision_node_id); const components = graph.nodes.filter(n => n.type === 'component' && path.nodes.has(n.id)); return <article className="card question-card" key={q.id}><div className="score"><small>PRIORITY</small><strong>{q.priority}</strong><span>SCORE</span></div><div className="question-body"><h3>{q.question}</h3><p>Decision: {node?.label || 'Unavailable'} · Criticality: {q.criticality}/3</p><p>Potentially affected: {components.map(c => c.label).join(', ') || 'None identified'}</p><label htmlFor={`answer-${q.id}`} className="input-label">CLIENT ANSWER</label><textarea id={`answer-${q.id}`} disabled={loading} value={drafts[q.id] || ''} onChange={e => setDrafts({...drafts, [q.id]: e.target.value})} placeholder="Enter the client’s response…" /></div></article> })}</div> : <div className="card dashboard-empty">No unresolved questions available.</div>}
    {error && <p className="feedback error" role="alert">{error} Your answers are preserved; you can retry.</p>}{notice && <p className="feedback" role="status">{notice}</p>}
    <button className="button primary" disabled={loading || !changes.length} onClick={apply}>{loading ? 'Applying clarifications…' : error ? 'Retry clarifications' : 'Apply Clarifications'}</button>
    {data.clarification_history.length > 0 && <section className="dashboard-section"><h2>Clarification history</h2>{data.clarification_history.map(a => <div className="card dashboard-empty" key={a.id}><strong>{questionLabels[a.question_id] || 'Earlier question unavailable'}</strong><p>{a.answer}</p></div>)}</section>}
    {demo && data.clarification_history.length > 0 && questions.length > 0 && <DemoResolution data={data} onApply={next => { onApply(next); setNotice('Demo decision manually resolved. Review the evidence, brief, and any earlier notes.'); setError('') }} />}
  </div>
}
