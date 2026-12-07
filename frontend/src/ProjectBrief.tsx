import { useEffect, useState } from 'react'
import { Copy, Download, RotateCcw } from 'lucide-react'
import type { AnalysisResponse } from './types/api'
import './brief.css'

export function generatedBrief(data: AnalysisResponse) {
  const confirmed = data.requirements.filter(r => r.status === 'confirmed')
  const questions = data.clarification_questions
  return [
    `# ${data.project_title || 'To be confirmed'}`,
    '', '## Objective', data.project_objective || 'To be confirmed',
    '', '## Generated brief', data.project_brief || 'To be confirmed',
    '', '## Confirmed scope', ...(confirmed.length ? confirmed.map(r => `- ${r.description}`) : ['To be confirmed']),
    '', '## Constraints', 'To be confirmed',
    '', '## Responsibilities', 'To be confirmed',
    '', '## Timeline', 'To be confirmed',
    '', '## Unresolved decisions', ...(questions.length ? questions.map(q => `- ${q.question} (Priority ${q.priority})`) : ['To be confirmed']),
  ].join('\n')
}
export function ProjectBrief({ data, demo }: { data: AnalysisResponse; demo: boolean }) {
  const [text, setText] = useState(() => generatedBrief(data))
  const [checked, setChecked] = useState(() => Object.fromEntries(data.deliverables_checklist.map(d => [d.id, d.completed])))
  const [message, setMessage] = useState('')
  useEffect(() => { setText(generatedBrief(data)); setChecked(Object.fromEntries(data.deliverables_checklist.map(d => [d.id, d.completed]))); setMessage('') }, [data])
  const checklist = data.deliverables_checklist.length ? data.deliverables_checklist.map(d => `- [${checked[d.id] ? 'x' : ' '}] ${d.description}`).join('\n') : 'To be confirmed'
  const questions = [...data.clarification_questions].sort((a,b) => b.priority - a.priority || a.id.localeCompare(b.id)).map((q, i) => `${i + 1}. ${q.question}`).join('\n') || 'To be confirmed'
  async function copy(value: string, label: string) {
    try { if (!navigator.clipboard?.writeText) throw new Error(); await navigator.clipboard.writeText(value); setMessage(`${label} copied.`) }
    catch { setMessage('Copy failed. Select the text and copy it manually.') }
  }
  function reset() {
    if (!window.confirm('Reset the brief and checklist to their generated values? Your edits will be lost.')) return
    setText(generatedBrief(data)); setChecked(Object.fromEntries(data.deliverables_checklist.map(d => [d.id, d.completed]))); setMessage('Brief and checklist reset.')
  }
  function download() {
    const blob = new Blob([`${text}\n\n## Deliverables checklist\n${checklist}\n`], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob), link = document.createElement('a')
    link.href = url; link.download = 'scopepilot-brief.md'; link.click(); URL.revokeObjectURL(url)
  }
  return <div className="brief-page">
    <div className="dashboard-heading"><div><div className="eyebrow"><span /> PROJECT WORKSPACE</div><h1>Project Brief<span>.</span></h1><p>Shape a clear starting point for your project.</p></div><span className={`badge badge-${demo ? 'amber' : 'teal'}`}>{demo ? 'DEMO DATA' : 'ANALYSIS'}</span></div>
    <div className="brief-notice">This is an editable draft. Manual edits do not change source evidence or requirement classifications. Confirm details before treating them as agreed scope.</div>
    <div className="brief-toolbar"><button className="button secondary" onClick={() => copy(text, 'Brief')}><Copy size={15}/> Copy Brief</button><button className="button secondary" onClick={() => copy(checklist, 'Checklist')}><Copy size={15}/> Copy Checklist</button><button className="button secondary" onClick={() => copy(questions, 'Client questions')}><Copy size={15}/> Copy Client Questions</button><button className="button secondary" onClick={download}><Download size={15}/> Download Markdown</button><button className="button secondary" onClick={reset}><RotateCcw size={15}/> Reset to generated brief</button></div>
    <p className="copy-status" role="status" aria-live="polite">{message}</p>
    <div className="brief-grid"><div className="card brief-editor"><div className="section-kicker">EDITABLE DRAFT · MARKDOWN</div><label htmlFor="brief-text">Project brief</label><textarea id="brief-text" value={text} onChange={e => setText(e.target.value)} spellCheck /></div>
      <aside className="card brief-checklist"><div className="section-kicker">DELIVERABLES</div><h2>Project checklist</h2><p>Checklist progress is local to this workspace.</p>{data.deliverables_checklist.length ? data.deliverables_checklist.map(d => <label key={d.id} className="deliverable"><input type="checkbox" checked={!!checked[d.id]} onChange={e => setChecked(current => ({...current, [d.id]: e.target.checked}))} /><span>{d.description}</span></label>) : <p>To be confirmed</p>}</aside></div>
  </div>
}
