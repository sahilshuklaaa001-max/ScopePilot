import { useMemo, useState } from 'react'
import { ArrowRight, Check, Copy, ShieldCheck } from 'lucide-react'
import type { AnalysisResponse, Evidence, Requirement } from './types/api'

type Status = 'all' | Requirement['status']
type Source = 'all' | 'original_request' | 'clarification' | 'none'
const tone = { confirmed: 'green', unclear: 'amber', missing: 'red' } as const

function sourceText(evidence: Evidence, data: AnalysisResponse): string | undefined {
  if (evidence.source_type === 'original_request') return evidence.source_id === 'original' ? data.original_request : undefined
  return data.clarification_history.find(answer => answer.id === evidence.source_id)?.answer
}
function matches(evidence: Evidence, data: AnalysisResponse) {
  const source = sourceText(evidence, data)
  return Boolean(evidence.quote && source?.includes(evidence.quote))
}
function Highlight({ text, quotes }: { text: string; quotes: string[] }) {
  const ranges: [number, number][] = []
  for (const quote of quotes) {
    if (!quote) continue
    let from = 0
    while (from < text.length) {
      const start = text.indexOf(quote, from)
      if (start < 0) break
      ranges.push([start, start + quote.length]); from = start + quote.length
    }
  }
  ranges.sort((a, b) => a[0] - b[0] || a[1] - b[1])
  const merged: [number, number][] = []
  for (const [start, end] of ranges) {
    const last = merged[merged.length - 1]
    if (last && start <= last[1]) last[1] = Math.max(end, last[1])
    else merged.push([start, end])
  }
  let cursor = 0
  return <>{merged.map(([start, end], i) => {
    const before = text.slice(cursor, start); cursor = end
    return <span key={i}>{before}<mark>{text.slice(start, end)}</mark></span>
  })}{text.slice(cursor)}</>
}
function reachable(data: AnalysisResponse, start: string) {
  const seen = new Set([start]), pending = [start]
  while (pending.length) {
    const node = pending.pop()
    for (const edge of data.dependency_graph.edges) if (edge.source === node && !seen.has(edge.target)) {
      seen.add(edge.target); pending.push(edge.target)
    }
  }
  return data.dependency_graph.nodes.filter(node => seen.has(node.id) && node.type === 'component')
}

export function Dashboard({ data, demo, onOverview, onClarify }: { data: AnalysisResponse; demo: boolean; onOverview: () => void; onClarify: () => void }) {
  const [status, setStatus] = useState<Status>('all')
  const [source, setSource] = useState<Source>('all')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [copyMessage, setCopyMessage] = useState('')
  const selected = data.requirements.find(r => r.id === selectedId)
  const filtered = data.requirements.filter(r => (status === 'all' || r.status === status) &&
    (source === 'all' || (source === 'none' ? r.evidence.length === 0 : r.evidence.some(e => e.source_type === source))))
  const questions = useMemo(() => [...data.clarification_questions].sort((a, b) => b.priority - a.priority || a.id.localeCompare(b.id)), [data])
  const highlights = (selected ? [selected] : data.requirements).flatMap(r => r.status === 'missing' ? [] : r.evidence.filter(e => e.source_type === 'original_request' && matches(e, data)).map(e => e.quote))
  async function copy(text: string, description: string) {
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable')
      await navigator.clipboard.writeText(text)
      setCopyMessage(`${description} copied.`)
    } catch { setCopyMessage('Copy failed. Select the question text and copy it manually.') }
  }
  return <div className="dashboard">
    <div className="dashboard-heading"><div><div className="eyebrow"><span /> ANALYSIS WORKSPACE</div><h1>Requirements<span>.</span></h1><p>{data.project_title} · {data.project_objective}</p></div><span className={`badge badge-${demo ? 'amber' : 'teal'}`}>{demo ? 'DEMO DATA' : 'ANALYSIS'}</span></div>
    <div className="dashboard-links"><button onClick={onOverview}>Overview <ArrowRight size={14} /></button><a href="#requirements-list">Requirements</a><a href="#evidence">EvidenceGuard</a><a href="#questions">Client questions</a></div>
    {data.warnings.length > 0 && <section className="review-warnings" aria-label="Analysis warnings"><strong>Review notes</strong><ul>{data.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul></section>}
    <section id="requirements-list" className="dashboard-section">
      <div className="dashboard-title"><div><div className="section-kicker">REQUIREMENT REVIEW</div><h2>Every detail, in context.</h2><p>Filter the extracted requirements and review their supporting evidence.</p></div><span className="badge badge-neutral">{filtered.length} OF {data.requirements.length}</span></div>
      <div className="filter-row"><label>Status<select value={status} onChange={e => setStatus(e.target.value as Status)}><option value="all">All statuses</option><option value="confirmed">Confirmed</option><option value="unclear">Unclear</option><option value="missing">Missing</option></select></label><label>Evidence source<select value={source} onChange={e => setSource(e.target.value as Source)}><option value="all">All sources</option><option value="original_request">Original request</option><option value="clarification">Clarification</option><option value="none">No evidence</option></select></label></div>
      {filtered.length === 0 ? <div className="card dashboard-empty">No requirements match these filters.</div> : <div className="requirements-list">{filtered.map(r => <article className="card requirement-card" key={r.id}>
        <div className="requirement-top"><span className={`badge badge-${tone[r.status]}`}>{r.status.toUpperCase()}</span><span className="requirement-id">{r.id}</span></div>
        <h3>{r.description}</h3>
        {r.status === 'missing' ? <p className="muted">No quotation supplied for this missing requirement.</p> : r.evidence.length === 0 ? <p className="unsupported">Unsupported: no evidence supplied.</p> : r.evidence.map((e, i) => <div className="evidence-quote" key={i}><span className={matches(e, data) ? 'verified' : 'unsupported'}>{matches(e, data) ? '✓ Exact source match' : '⚠ Unsupported source match'} · {e.source_type === 'original_request' ? 'Original request' : 'Clarification'}</span><blockquote>“{e.quote}”</blockquote></div>)}
        {r.status !== 'missing' && r.evidence.some(e => Boolean(e.quote)) && <a className="text-link" href="#evidence" onClick={() => setSelectedId(r.id)}>Locate evidence <ArrowRight size={14} /></a>}
      </article>)}</div>}
    </section>
    <section id="evidence" className="dashboard-section">
      <div className="dashboard-title"><div><div className="section-kicker">EVIDENCEGUARD</div><h2>Trace it back to the source.</h2><p>Choose a requirement to locate its exact quotation. A matching quotation does not guarantee the interpretation is correct.</p></div><ShieldCheck className="evidence-icon" size={23} /></div>
      <div className="evidence-grid"><div className="card source-card"><div className="section-kicker">ORIGINAL CLIENT REQUEST</div><p className="source-text"><Highlight text={data.original_request} quotes={highlights} /></p><p className="muted">{selected ? 'Showing matches for the selected requirement.' : 'Showing all verified original-request quotations.'}</p>
        {selected?.status !== 'missing' && selected?.evidence.filter(e => e.source_type === 'clarification').map((e, i) => <div className="clarification-source" key={i}><div className="section-kicker">CLARIFICATION · {e.source_id}</div><p className="source-text">{sourceText(e, data) ? <Highlight text={sourceText(e, data)!} quotes={matches(e, data) ? [e.quote] : []} /> : 'Source unavailable.'}</p></div>)}
      </div><div className="card evidence-picker"><div className="section-kicker">SELECT A REQUIREMENT</div><button className={`evidence-choice ${selectedId === null ? 'selected' : ''}`} onClick={() => setSelectedId(null)}>All verified quotations</button>{data.requirements.map(r => <button key={r.id} className={`evidence-choice ${selectedId === r.id ? 'selected' : ''}`} onClick={() => setSelectedId(r.id)} aria-pressed={selectedId === r.id}><span className={`evidence-dot ${r.status}`} /><span>{r.description}</span></button>)}
        {selected && <div className="selection-detail">{selected.status === 'missing' ? 'Missing requirement: no quotation is available.' : selected.evidence.length === 0 ? 'Unsupported: no evidence supplied.' : selected.evidence.map((e, i) => <p key={i} className={matches(e, data) ? 'verified' : 'unsupported'}>{matches(e, data) ? '✓ Exact source match' : '⚠ Unsupported: quote or source does not match'} · {e.source_type === 'original_request' ? 'Original request' : 'Clarification'}</p>)}</div>}
      </div></div>
    </section>
    <section id="questions" className="dashboard-section">
      <button className="button secondary" onClick={onClarify}>Answer in ClarifyLoop <ArrowRight size={15} /></button>
      <div className="dashboard-title"><div><div className="section-kicker">CLARIFICATION QUEUE</div><h2>Questions that move things forward.</h2><p>Ordered by the provided priority score. Scores are not probabilities.</p></div><button className="button secondary" disabled={!questions.length} onClick={() => copy(questions.map((q, i) => `${i + 1}. ${q.question}`).join('\n'), 'All questions')}><Copy size={15} /> Copy All Questions</button></div>
      <p className="copy-status" role="status" aria-live="polite">{copyMessage}</p>
      {questions.length === 0 ? <div className="card dashboard-empty">No clarification questions in this analysis.</div> : <div className="questions-list">{questions.map(q => {
        const components = reachable(data, q.decision_node_id)
        const relevant = data.dependency_graph.edges.filter(e => e.source === q.decision_node_id || components.some(c => c.id === e.source))
        return <article className="card question-card" key={q.id}><div className="score"><small>PRIORITY</small><strong>{q.priority}</strong><span>SCORE</span></div><div className="question-body"><h3>{q.question}</h3><div className="question-meta"><span>Criticality: {q.criticality} / 3</span><span>{q.reachable_affected_components} affected component{q.reachable_affected_components === 1 ? '' : 's'}</span></div><p><strong>Potentially affected:</strong> {components.map(c => c.label).join(', ') || 'None identified'}</p>{relevant.map(e => <p className="relationship" key={e.id}>{e.explanation}</p>)}</div><button className="button secondary copy-one" onClick={() => copy(q.question, 'Question')}><Copy size={14} /> Copy Question</button></article>
      })}</div>}
    </section>
    <div className="dashboard-end"><Check size={14} /> Evidence and potential impacts are subject to review.</div>
  </div>
}
