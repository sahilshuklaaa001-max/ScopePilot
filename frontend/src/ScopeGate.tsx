import { useEffect, useState } from 'react'
import { api } from './services/api'
import type { AcceptanceCriterion, AnalysisResponse, ReadinessResult } from './types/api'

export function ScopeGate({ data, demo, criteria, onChange, onNavigate }: { data: AnalysisResponse; demo: boolean; criteria: AcceptanceCriterion[]; onChange: (items: AcceptanceCriterion[]) => void; onNavigate: (section: 'Requirements' | 'ClarifyLoop' | 'ImpactGraph') => void }) {
  const [report, setReport] = useState<ReadinessResult | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  const [retry, setRetry] = useState(0)
  const [requirementId, setRequirementId] = useState('')
  const [description, setDescription] = useState('')
  const [origin, setOrigin] = useState<AcceptanceCriterion['origin']>('owner_suggested')
  const [sourceId, setSourceId] = useState('original')
  const [quote, setQuote] = useState('')
  const [formError, setFormError] = useState('')
  const selected = data.requirements.some(r => r.id === requirementId) ? requirementId : data.requirements[0]?.id || ''
  useEffect(() => {
    let active = true
    setBusy(true); setError('')
    api.readiness(data, criteria).then(value => { if (active) setReport(value) }).catch(cause => { if (active) { setReport(null); setError(cause instanceof Error ? cause.message : 'Readiness is unavailable.') } }).finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [data, criteria, retry])
  function add() {
    if (!selected || !description.trim()) { setFormError('Choose a requirement and describe a measurable criterion.'); return }
    const source = sourceId === 'original' ? data.original_request : data.clarification_history.find(a => a.id === sourceId)?.answer
    if (origin === 'client_confirmed' && (!quote.trim() || !source?.includes(quote))) { setFormError('Provide an exact quotation from the selected source.'); return }
    onChange([...criteria, { id: `criterion-${crypto.randomUUID()}`, requirement_id: selected, description: description.trim(), origin, evidence: origin === 'client_confirmed' ? { source_type: sourceId === 'original' ? 'original_request' : 'clarification', source_id: sourceId, quote } : null }])
    setDescription(''); setQuote(''); setFormError('')
  }
  return <div className="dashboard"><div className="dashboard-heading"><div><div className="eyebrow"><span /> PROJECT READINESS</div><h1>ScopeGate<span>.</span></h1><p>See what needs attention before committing to scope.</p></div><span className={`badge badge-${demo ? 'amber' : 'teal'}`}>{demo ? 'DEMO DATA' : 'WORKSPACE'}</span></div>
    <p className="impact-note">This deterministic score is a readiness heuristic, not a probability of project success. Missing or unidentified information can still exist.</p>
    {busy && <p role="status">Calculating readiness…</p>}{error && <div role="alert"><p>{error}</p><button className="button secondary" onClick={() => setRetry(n => n + 1)}>Retry readiness</button></div>}
    {report && !error && !busy && <><section className="card gate-score"><div className="gate-ring" style={{ background: `conic-gradient(#59d8c5 ${Math.max(0, Math.min(100, report.score))}%, #263a4b 0)` }} role="img" aria-label={`Readiness ${report.score} out of 100`}><div><strong>{report.score}</strong><span> / 100</span></div></div><div className="gate-score-copy"><div className="section-kicker">READINESS HEURISTIC</div><h2>Know what needs attention.</h2><p>Weighted across five dimensions. Not a probability of success.</p></div></section><div className="requirements-list">{report.dimensions.map(d => <article className="card requirement-card" key={d.key}><h3>{d.label}: {d.score}/100</h3><progress aria-label={d.label} value={d.score} max={100} /><p>Weight: {d.weight}%</p><details><summary>How this is calculated</summary><p>{d.explanation}</p></details></article>)}</div>
      <section className="dashboard-section"><h2>Critical blockers</h2>{report.blockers.length ? <div className="gate-actions">{report.blockers.map(b => <article className="card gate-action" key={b}><span className="gate-action-tag">NEEDS ATTENTION</span><p>{b}</p></article>)}</div> : <p>No blockers identified by these checks; review the scope manually.</p>}<h2>Next actions</h2><div className="gate-actions">{report.recommendations.map(r => <article className="card gate-action" key={r}><p>{r}</p></article>)}</div><div className="request-actions"><button className="button secondary" onClick={() => onNavigate("Requirements")}>Review requirements</button><button className="button secondary" onClick={() => onNavigate("ClarifyLoop")}>Resolve questions</button><button className="button secondary" onClick={() => onNavigate("ImpactGraph")}>Explore impact</button></div><h2>High-impact unresolved decisions</h2>{report.high_impact_decisions.length ? report.high_impact_decisions.map(q => <p key={q.id}>{q.question} · Priority {q.priority} · {q.affected_components} potentially affected components</p>) : <p>No high-impact decisions identified.</p>}</section></>}
    <section className="dashboard-section"><h2>Acceptance criteria</h2><p>Write specific, measurable checks. Owner suggestions are not confirmed scope. A source match alone does not verify interpretation.</p><button className="button secondary" disabled={!selected} onClick={() => { const req = data.requirements.find(r => r.id === selected); if (req) { setDescription(`Verify with the client: ${req.description}`); setOrigin('owner_suggested'); setFormError('') } }}>Suggest a starting point</button><p className="muted">Uses the selected requirement as a draft prompt. Refine it into a measurable check; no AI is called.</p>
      {criteria.length ? criteria.map(c => <article key={c.id} className="card dashboard-empty"><strong>{c.description}</strong><p>Requirement: {data.requirements.find(r => r.id === c.requirement_id)?.description || `Unavailable (${c.requirement_id})`}</p><p>{c.origin === 'owner_suggested' ? 'Owner-suggested — not client-confirmed' : `Client-confirmed claim — source quote: “${c.evidence?.quote}”`}</p><button className="button secondary" onClick={() => onChange(criteria.filter(item => item.id !== c.id))}>Remove criterion</button></article>) : <p>No acceptance criteria yet.</p>}
      {data.requirements.length ? <div className="card dashboard-empty"><div className="filter-row"><label>Requirement<select value={selected} onChange={e => setRequirementId(e.target.value)}>{data.requirements.map(r => <option key={r.id} value={r.id}>{r.description}</option>)}</select></label><label>Attribution<select value={origin} onChange={e => setOrigin(e.target.value as AcceptanceCriterion['origin'])}><option value="owner_suggested">Owner-suggested</option><option value="client_confirmed">Client-confirmed claim</option></select></label></div><label htmlFor="criterion-description">Measurable criterion</label><textarea id="criterion-description" value={description} onChange={e => setDescription(e.target.value)} placeholder="For example: A booking confirmation appears within 5 seconds." />
        {origin === 'client_confirmed' && <><div className="filter-row"><label>Evidence source<select value={sourceId} onChange={e => setSourceId(e.target.value)}><option value="original">Original request</option>{data.clarification_history.map(a => <option key={a.id} value={a.id}>Clarification: {a.answer.slice(0, 60)}</option>)}</select></label></div><label htmlFor="criterion-quote">Exact supporting quote</label><textarea id="criterion-quote" value={quote} onChange={e => setQuote(e.target.value)} /></>}{formError && <p role="alert">{formError}</p>}<button className="button secondary" onClick={add}>Add criterion</button></div> : <p>Analyze a request to add criteria.</p>}
    </section>
  </div>
}
