import { lazy, Suspense, useEffect, useState, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { Activity, ArrowDownRight, ArrowRight, Check, ChevronRight, CircleAlert, ClipboardList, FileText, GitBranch, LayoutDashboard, LoaderCircle, PanelLeft, Plus, ScanLine, ShieldCheck, Sparkles, Waypoints, X } from 'lucide-react'
import { api, demoAnalysis } from './services/api'
import type { AcceptanceCriterion, AnalysisResponse, AppliedScenario, ProjectVersion, VersionDiff } from './types/api'
import { Dashboard } from './Dashboard'
import { ProjectBrief, generatedBrief } from './ProjectBrief'
import { ClarifyLoop } from './ClarifyLoop'
import { ScopeLockOwner, ScopeLockReviewer } from './ScopeLock'
import { VersionComparison } from './VersionComparison'
import { ScopeGate } from './ScopeGate'
const ScopeTwin = lazy(() => import('./ScopeTwin').then(module => ({ default: module.ScopeTwin })))

const ImpactGraph = lazy(() => import('./ImpactGraph').then(module => ({ default: module.ImpactGraph })))

type Section = 'Overview' | 'New Analysis' | 'Requirements' | 'ImpactGraph' | 'Project Brief' | 'ClarifyLoop' | 'ScopeLock' | 'ScopeGate' | 'ScopeTwin'
const nav: { label: Section; icon: typeof LayoutDashboard }[] = [
  { label: 'Overview', icon: LayoutDashboard }, { label: 'New Analysis', icon: Plus },
  { label: 'Requirements', icon: ClipboardList }, { label: 'ImpactGraph', icon: GitBranch },
  { label: 'ClarifyLoop', icon: Activity },
  { label: 'ScopeTwin', icon: Waypoints },
  { label: 'ScopeGate', icon: ShieldCheck },
  { label: 'ScopeLock', icon: ShieldCheck },
  { label: 'Project Brief', icon: FileText },
]
function Button({ children, className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={`button ${className}`} {...props}>{children}</button>
}
function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`card ${className}`}>{children}</div>
}
function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: string }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}
function LoadingState() {
  return <div className="feedback" role="status"><LoaderCircle size={17} className="spin" /> Analyzing your request…</div>
}
function ErrorState({ message }: { message: string }) {
  return <div className="feedback error" role="alert"><CircleAlert size={17} /> {message}</div>
}
function Logo() {
  return <div className="brand"><span className="brand-icon"><Waypoints size={22} strokeWidth={2.3} /></span><div><strong>ScopePilot<span className="brand-dot">.</span></strong><small>CLARITY BEFORE COMMITMENT</small></div></div>
}

const PROJECT_IDS_KEY = 'scopepilot.project-ids'
const LAST_PROJECT_KEY = 'scopepilot.last-project-id'
function readProjectIds(): string[] {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(PROJECT_IDS_KEY) || '[]')
    const ids = Array.isArray(stored) ? stored.filter((id): id is string => typeof id === 'string' && /^[\da-f-]{36}$/i.test(id)) : []
    const last = localStorage.getItem(LAST_PROJECT_KEY)
    return [...new Set(last && /^[\da-f-]{36}$/i.test(last) ? [...ids, last] : ids)]
  } catch { return [] }
}

function App() {
  const [section, setSection] = useState<Section>('Overview')
  const [input, setInput] = useState('')
  const [result, setResult] = useState<AnalysisResponse | null>(null)
  const [demo, setDemo] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const [questionLabels, setQuestionLabels] = useState<Record<string, string>>({})
  const [criteria, setCriteria] = useState<AcceptanceCriterion[]>([])
  const [appliedScenario, setAppliedScenario] = useState<AppliedScenario | null>(null)
  const [scenarioDraftDirty, setScenarioDraftDirty] = useState(false)
  const [workspaceVersion, setWorkspaceVersion] = useState(0)
  const [briefDraft, setBriefDraft] = useState<string | undefined>()
  const [saved, setSaved] = useState<{ id: string; version: number } | null>(null)
  const [approvedVersions, setApprovedVersions] = useState<number[]>([])
  const [projectBusy, setProjectBusy] = useState(true)
  const [projectMessage, setProjectMessage] = useState('')
  const [savedSnapshot, setSavedSnapshot] = useState('')
  const [projectIds, setProjectIds] = useState<string[]>(readProjectIds)
  const [projectNames, setProjectNames] = useState<Record<string, string>>({})
  const [selectedProject, setSelectedProject] = useState('')
  const [versions, setVersions] = useState<ProjectVersion[]>([])
  const [viewedVersion, setViewedVersion] = useState<ProjectVersion | null>(null)
  const [versionDiff, setVersionDiff] = useState<VersionDiff | null>(null)
  const currentSnapshot = result ? JSON.stringify({ analysis: result, editable_brief: briefDraft ?? generatedBrief(result), is_demo: demo, question_labels: questionLabels, request_draft: input, acceptance_criteria: criteria, applied_scenario: appliedScenario }) : ''
  const hasUnsavedChanges = (!!result && currentSnapshot !== savedSnapshot) || (!result && !!input.trim())

  useEffect(() => {
    if (!hasUnsavedChanges && !scenarioDraftDirty) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [hasUnsavedChanges, scenarioDraftDirty])

  useEffect(() => {
    let active = true
    Promise.allSettled(projectIds.map(async id => [id, (await api.getProject(id)).snapshot.analysis.project_title] as const)).then(items => {
      if (active) setProjectNames(Object.fromEntries(items.flatMap(item => item.status === 'fulfilled' ? [item.value] : [])))
    })
    return () => { active = false }
  }, [projectIds])

  useEffect(() => {
    let active = true
    setApprovedVersions([])
    if (saved) api.listBaselines(saved.id).then(items => { if (active) setApprovedVersions(items.map(item => item.version_number)) }).catch(() => { if (active) setApprovedVersions([]) })
    return () => { active = false }
  }, [saved?.id, saved?.version, section])

  useEffect(() => {
    let active = true
    async function restore() {
      try {
        const id = localStorage.getItem(LAST_PROJECT_KEY)
        if (!id) return
        setProjectBusy(true)
        const version = await api.getProject(id)
        if (!active) return
        setResult(version.snapshot.analysis); setInput(version.snapshot.request_draft ?? version.snapshot.analysis.original_request)
        setDemo(version.snapshot.is_demo); setBriefDraft(version.snapshot.editable_brief)
        setQuestionLabels(version.snapshot.question_labels)
        setCriteria(version.snapshot.acceptance_criteria)
        setAppliedScenario(version.snapshot.applied_scenario)
        setSaved({ id, version: version.number }); setWorkspaceVersion(v => v + 1)
        setSelectedProject(id)
        setSavedSnapshot(JSON.stringify({ ...version.snapshot, request_draft: version.snapshot.request_draft ?? version.snapshot.analysis.original_request }))
        setProjectMessage(`Restored saved version ${version.number}.`)
      } catch { if (active) setProjectMessage('Could not restore the saved project. Check the connection and reload to retry.') }
      finally { if (active) setProjectBusy(false) }
    }
    void restore()
    return () => { active = false }
  }, [])

  async function saveWorkspace() {
    if (!result || projectBusy) return
    setProjectBusy(true); setProjectMessage('')
    try {
      const snapshot = { analysis: result, editable_brief: briefDraft ?? generatedBrief(result), is_demo: demo, question_labels: questionLabels, request_draft: input, acceptance_criteria: criteria, applied_scenario: appliedScenario }
      if (saved) {
        const version = await api.saveProject(saved.id, saved.version, snapshot)
        setSaved({ ...saved, version: version.number }); setProjectMessage(`Saved version ${version.number}.`)
      } else {
        const created = await api.createProject(snapshot)
        const id = created.version.project_id
        setSaved({ id, version: created.version.number })
        try {
          const ids = [...new Set([...readProjectIds(), id])]
          localStorage.setItem(PROJECT_IDS_KEY, JSON.stringify(ids)); localStorage.setItem(LAST_PROJECT_KEY, id)
          setProjectIds(ids); setSelectedProject(id); setProjectMessage('Project saved in this browser.')
        }
        catch { setProjectMessage('Project saved, but this browser could not remember it for restoration.') }
      }
      setVersions([]); setViewedVersion(null); setVersionDiff(null)
      setSavedSnapshot(JSON.stringify(snapshot))
    } catch (cause) { setProjectMessage(cause instanceof Error ? cause.message : 'Could not save project.') }
    finally { setProjectBusy(false) }
  }

  async function openProject() {
    if (!selectedProject || projectBusy || loading) return
    if ((hasUnsavedChanges || scenarioDraftDirty) && !window.confirm('Open another project? Unsaved changes in this workspace will be lost.')) return
    setProjectBusy(true); setProjectMessage('')
    try {
      const version = await api.getProject(selectedProject)
      setResult(version.snapshot.analysis); setInput(version.snapshot.request_draft ?? version.snapshot.analysis.original_request)
      setDemo(version.snapshot.is_demo); setBriefDraft(version.snapshot.editable_brief)
      setQuestionLabels(version.snapshot.question_labels); setSaved({ id: selectedProject, version: version.number })
      setCriteria(version.snapshot.acceptance_criteria)
      setAppliedScenario(version.snapshot.applied_scenario)
      setSavedSnapshot(JSON.stringify({ ...version.snapshot, request_draft: version.snapshot.request_draft ?? version.snapshot.analysis.original_request })); setWorkspaceVersion(v => v + 1)
      setVersions([]); setViewedVersion(null); setVersionDiff(null); setSection('Overview')
      try { localStorage.setItem(LAST_PROJECT_KEY, selectedProject) } catch { /* Still usable until reload. */ }
      setProjectMessage(`Opened saved version ${version.number}.`)
    } catch (cause) { setProjectMessage(cause instanceof Error ? cause.message : 'Could not open the saved project.') }
    finally { setProjectBusy(false) }
  }
  async function showVersions() {
    if (!saved || projectBusy) return
    setProjectBusy(true); setProjectMessage('')
    try { setVersions(await api.getProjectVersions(saved.id)); setViewedVersion(null); setVersionDiff(null) }
    catch (cause) { setProjectMessage(cause instanceof Error ? cause.message : 'Could not load project versions.') }
    finally { setProjectBusy(false) }
  }
  async function compareVersion(version: ProjectVersion) {
    if (!saved || projectBusy) return
    setProjectBusy(true); setProjectMessage('')
    try { setVersionDiff(await api.compareVersions(saved.id, version.number, saved.version)) }
    catch (cause) { setProjectMessage(cause instanceof Error ? cause.message : 'Could not compare versions.') }
    finally { setProjectBusy(false) }
  }
  async function reopenDecision(version: ProjectVersion, questionId: string) {
    if (!saved || projectBusy || hasUnsavedChanges) return
    if (!window.confirm('Reopen this historical decision as a new version? Requirements and the edited brief will be preserved for review.')) return
    setProjectBusy(true); setProjectMessage('')
    try {
      const updated = await api.reopenDecision(saved.id, saved.version, version.number, questionId)
      setResult(updated.snapshot.analysis); setInput(updated.snapshot.request_draft ?? updated.snapshot.analysis.original_request)
      setDemo(updated.snapshot.is_demo); setBriefDraft(updated.snapshot.editable_brief); setQuestionLabels(updated.snapshot.question_labels)
      setCriteria(updated.snapshot.acceptance_criteria)
      setAppliedScenario(updated.snapshot.applied_scenario)
      setSaved({ id: saved.id, version: updated.number }); setSavedSnapshot(JSON.stringify({ ...updated.snapshot, request_draft: updated.snapshot.request_draft ?? updated.snapshot.analysis.original_request }))
      setWorkspaceVersion(v => v + 1); setVersions([]); setViewedVersion(null); setVersionDiff(null); setSection('ClarifyLoop')
      setProjectMessage(`Decision reopened in version ${updated.number}. Review any related requirements and brief manually.`)
    } catch (cause) { setProjectMessage(cause instanceof Error ? cause.message : 'Could not reopen the decision.') }
    finally { setProjectBusy(false) }
  }
  function applyScenario(version: ProjectVersion) {
    setResult(version.snapshot.analysis); setInput(version.snapshot.request_draft ?? version.snapshot.analysis.original_request)
    setDemo(version.snapshot.is_demo); setBriefDraft(version.snapshot.editable_brief); setQuestionLabels(version.snapshot.question_labels)
    setCriteria(version.snapshot.acceptance_criteria); setAppliedScenario(version.snapshot.applied_scenario)
    setSaved({ id: version.project_id, version: version.number }); setSavedSnapshot(JSON.stringify({ ...version.snapshot, request_draft: version.snapshot.request_draft ?? version.snapshot.analysis.original_request }))
    setWorkspaceVersion(v => v + 1); setVersions([]); setViewedVersion(null); setVersionDiff(null); setSection('ImpactGraph')
    setProjectMessage(`Scenario applied as version ${version.number}. Assumptions and modeled relationships remain unconfirmed.`)
  }
  function rememberQuestions(analysis: AnalysisResponse, replace = false) {
    setQuestionLabels(current => ({ ...(replace ? {} : current), ...Object.fromEntries(analysis.clarification_questions.map(q => [q.id, q.question])) }))
  }

  function navigate(next: Section) {
    if (section === 'ScopeTwin' && next !== section && scenarioDraftDirty && !window.confirm('Leave ScopeTwin? Your unsaved scenario draft will be lost.')) return
    if (next === 'New Analysis') {
      if (loading || projectBusy) return
      if ((input.trim() || result) && !window.confirm('Start a new analysis? Your current request and analysis will be cleared.')) return
      setInput(''); setResult(null); setDemo(false); setError(''); setQuestionLabels({}); setCriteria([]); setAppliedScenario(null); setSaved(null); setBriefDraft(undefined); setVersions([]); setViewedVersion(null)
    }
    setSection(next); setMenuOpen(false)
  }
  function loadExample() {
    if ((result || input.trim()) && !window.confirm('Load the example? Your current request and analysis will be replaced.')) return
    setInput(demoAnalysis.original_request)
    setResult(demoAnalysis)
    setSaved(null); setBriefDraft(undefined); setCriteria([]); setAppliedScenario(null)
    setWorkspaceVersion(version => version + 1)
    rememberQuestions(demoAnalysis, true)
    setDemo(true)
    setError('')
  }
  async function analyze() {
    if (!input.trim()) { setError('Add a project request to get started.'); return }
    if (result && !window.confirm('Run a new analysis? The current analysis and brief edits will be replaced if it succeeds.')) return
    setError(''); setLoading(true)
    try { const next = await api.analyze({ original_request: input }); setResult(next); setSaved(null); setBriefDraft(undefined); setCriteria([]); setAppliedScenario(null); setWorkspaceVersion(version => version + 1); rememberQuestions(next, true); setDemo(false) }
    catch (cause) { setError(cause instanceof TypeError ? 'Could not reach the analysis service. Check the backend connection and try again.' : cause instanceof Error ? cause.message : 'Analysis is unavailable. Please try again.') }
    finally { setLoading(false) }
  }
  const counts = (status: 'confirmed' | 'unclear' | 'missing') => result?.requirements.filter((r) => r.status === status).length ?? 0
  return <div className="app-shell">
    <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`} aria-label="Main navigation">
      <div className="sidebar-top"><Logo /><button className="mobile-close icon-button" onClick={() => setMenuOpen(false)} aria-label="Close navigation"><X size={20} /></button></div>
      <div className="workspace-label">WORKSPACE <span>01</span></div>
      <nav>{nav.map(({ label, icon: Icon }) => <button key={label} className={`nav-item ${section === label ? 'active' : ''}`} aria-current={section === label ? 'page' : undefined} onClick={() => navigate(label)}><Icon size={18} /><span>{label}</span>{label === 'New Analysis' && <span className="nav-plus">+</span>}</button>)}</nav>
      <div className="sidebar-bottom">
        <div className="sidebar-tip"><span className="tip-icon"><Sparkles size={16} /></span><strong>Better briefs start here.</strong><p>Turn uncertainty into a plan everyone can agree on.</p></div>
        <div className="team"><span className="avatar">HR</span><div><strong>Hard Red Coders</strong><small>Team workspace</small></div><ChevronRight size={16} /></div>
      </div>
    </aside>
    {menuOpen && <button className="backdrop" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
    <main className="main">
      <header className="topbar"><div className="breadcrumb"><button className="mobile-menu icon-button" onClick={() => setMenuOpen(true)} aria-label="Open navigation"><PanelLeft size={21} /></button><span>Workspace</span><ChevronRight size={14} /><strong>{section}</strong></div><div className="top-actions"><span className="status-dot" /> <span className="workspace-status">Your workspace</span><span className="top-avatar">HR</span></div></header>
      <div className="content">
        <div className="overview-detail project-toolbar"><div><strong>{result ? saved ? `${result.project_title || 'Untitled project'} · v${saved.version}${hasUnsavedChanges ? ' · Unsaved changes' : ' · Saved'}` : 'Unsaved project' : 'Saved projects'}</strong><p>Ownership is bound to this browser. Save before switching projects or refreshing.</p>{projectMessage && <p role="status">{projectMessage}</p>}</div><div className="request-actions project-controls">{projectIds.length > 0 && <><label htmlFor="saved-projects">Open saved project</label><select id="saved-projects" value={selectedProject} disabled={projectBusy} onChange={e => setSelectedProject(e.target.value)}><option value="">Choose a project</option>{projectIds.map((id, index) => <option key={id} value={id}>{projectNames[id] || `Project ${index + 1} · ${id.slice(0, 8)}`}</option>)}</select><Button className="secondary" disabled={projectBusy || !selectedProject} onClick={openProject}>Open</Button></>}{saved && <Button className="secondary" disabled={projectBusy} onClick={showVersions}>Version history</Button>}{result && <Button className="secondary" disabled={projectBusy} onClick={saveWorkspace}>{projectBusy ? 'Working…' : 'Save project'}</Button>}</div></div>
        {result && appliedScenario && <div className="impact-note" role="note"><strong>Applied scenario: {appliedScenario.name}.</strong> These assumptions are hypothetical and are not confirmed scope: {appliedScenario.assumptions.map(a => a.description).join(' · ')}</div>}
        {section === 'Project Brief' && saved && approvedVersions.includes(saved.version) && <div className="impact-note" role="status"><strong>Version {saved.version} has an approved baseline.</strong> {hasUnsavedChanges ? 'Your current unsaved edits are not included in that approval.' : 'The saved brief belongs to that reviewed version.'}</div>}
        {versions.length > 0 && <section className="card dashboard-section" aria-label="Project version history"><h2>Version history</h2><p>Snapshots are read-only. Viewing an earlier version does not change the current workspace.</p><div className="request-actions">{versions.map(v => <Button key={v.id} className="secondary" onClick={() => { setViewedVersion(v); setVersionDiff(null) }}>Version {v.number} · {new Date(v.created_at).toLocaleString()}</Button>)}<Button className="secondary" onClick={() => { setVersions([]); setViewedVersion(null); setVersionDiff(null) }}>Close history</Button></div>{viewedVersion && <div><h3>Version {viewedVersion.number}: {viewedVersion.snapshot.analysis.project_title}</h3><p>{viewedVersion.snapshot.is_demo ? 'Demo data · ' : ''}{viewedVersion.snapshot.analysis.requirements.length} requirements · {viewedVersion.snapshot.analysis.clarification_questions.length} open questions</p><label htmlFor="version-brief">Saved brief (read-only)</label><textarea id="version-brief" readOnly value={viewedVersion.snapshot.editable_brief} /><Button className="secondary" disabled={projectBusy} onClick={() => void compareVersion(viewedVersion)}>Compare with current version</Button>{versionDiff && <VersionComparison diff={versionDiff} />}{saved && viewedVersion.number !== saved.version && viewedVersion.snapshot.analysis.clarification_questions.length > 0 && <section><h3>Reopen a historical decision</h3><p>Reopening creates a version and preserves the current requirements, evidence and edited brief. Review them manually afterward.</p>{hasUnsavedChanges && <p>Save your changes before reopening a decision.</p>}{viewedVersion.snapshot.analysis.clarification_questions.map(q => <div key={q.id}><p>{q.question}</p><Button className="secondary" disabled={projectBusy || hasUnsavedChanges || !!result?.clarification_questions.some(current => current.id === q.id || current.decision_node_id === q.decision_node_id)} onClick={() => void reopenDecision(viewedVersion, q.id)}>Reopen decision</Button></div>)}</section>}</div>}</section>}
        <div inert={projectBusy || undefined}>
        {(section === 'Overview' || section === 'New Analysis') ? <>
          <div className="page-heading"><div><div className="eyebrow"><span /> YOUR PROJECT WORKSPACE</div><h1>Clarity starts here<span>.</span></h1><p>Turn a project request into a clearer path forward.</p></div><Badge tone="teal"><Activity size={13} /> WORKSPACE READY</Badge></div>
          <div className="intro-grid">
            <Card className="request-card">
              <div className="card-heading"><div className="heading-icon teal"><ScanLine size={20} /></div><div><div className="section-kicker">START WITH THE DETAILS</div><h2>New project analysis</h2></div><span className="step">01 <span>/ 03</span></span></div>
              <p className="card-description">Every great project starts with understanding the ask. Paste your client’s request below to get started.</p>
              <label htmlFor="request" className="input-label">PROJECT REQUEST <span>CLIENT'S WORDS</span></label>
              <textarea id="request" value={input} disabled={loading || projectBusy} onChange={(event) => { setInput(event.target.value); setError('') }} placeholder="e.g. We need a website where customers can book classes..." />
              <div className="input-meta"><span>Include as much context as you have.</span><span>{input.length} characters</span></div>
              <div className="request-actions"><Button className="primary" onClick={analyze} disabled={loading || projectBusy}><Sparkles size={16} /> Analyse Request <ArrowRight size={16} /></Button><Button className="secondary" onClick={loadExample} disabled={loading || projectBusy}>Try Interactive Demo</Button></div>
              {loading && <LoadingState />}{error && <ErrorState message={error} />}
              <div className="demo-note"><CircleAlert size={15} /><span><strong>Demo available.</strong> The interactive demo displays sample data, not an AI analysis.</span></div>
            </Card>
            <div className="side-stack">
              <Card className="how-card"><div className="section-kicker">THE SCOPEPILOT WAY</div><h2>From request to<br />ready-to-build.</h2><p>Bring the important details into focus before work begins.</p><div className="steps">
                <div><span>01</span><section><strong>Understand the ask</strong><small>Capture requirements from the source.</small></section></div>
                <div><span>02</span><section><strong>Connect the dots</strong><small>See where decisions could have an impact.</small></section></div>
                <div><span>03</span><section><strong>Move forward clearly</strong><small>Align on a brief with confidence.</small></section></div>
              </div></Card>
              <div className="quote-card"><ShieldCheck size={19} /><div><strong>Grounded in evidence</strong><p>Keep the client's original words close to every requirement.</p></div></div>
            </div>
          </div>
          <div className="results-heading"><div><div className="section-kicker">YOUR ANALYSIS</div><h2>{result ? result.project_title : 'A clearer picture, at a glance.'}</h2></div>{result && <Badge tone={demo ? 'amber' : 'teal'}>{demo ? 'DEMO DATA' : 'ANALYSIS'}</Badge>}</div>
          {result && input !== result.original_request && <p className="analysis-notice">The results below relate to the last analyzed request, not the current draft.</p>}
          {result && result.warnings.length > 0 && <div className="review-warnings" role="status"><strong>Review notes</strong><ul>{result.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul></div>}
          {result ? <div className="summary-grid">
            <Card className="summary-card"><div className="summary-top"><span>REQUIREMENTS</span><ClipboardList size={18} /></div><strong>{result.requirements.length.toString().padStart(2, '0')}</strong><p>Identified in this {demo ? 'example' : 'analysis'}</p><div className="summary-badges"><Badge tone="green">{counts('confirmed')} confirmed</Badge><Badge tone="amber">{counts('unclear')} unclear</Badge><Badge tone="red">{counts('missing')} missing</Badge></div></Card>
            <Card className="summary-card"><div className="summary-top"><span>OPEN QUESTIONS</span><CircleAlert size={18} /></div><strong>{result.clarification_questions.length.toString().padStart(2, '0')}</strong><p>Decisions to clarify</p><div className="summary-foot">Prioritized by potential impact <ArrowDownRight size={15} /></div></Card>
            <Card className="summary-card"><div className="summary-top"><span>PROJECT OBJECTIVE</span><Check size={18} /></div><p className="objective">{result.project_objective}</p><div className="summary-foot">A starting point for your brief <ArrowDownRight size={15} /></div></Card>
          </div> : <Card className="empty-state"><div className="empty-icon"><Waypoints size={23} /></div><div><strong>Your next project starts with a request.</strong><p>Analysis highlights will appear here once you’re ready to begin.</p></div><span>NOTHING HERE YET</span></Card>}
          {result && <div className="overview-detail"><div><strong>Unresolved decisions</strong><p>{result.clarification_questions.length ? result.clarification_questions.map(q => q.question).join(' · ') : 'No open questions identified.'}</p></div><Button className="secondary" onClick={() => navigate('Requirements')}>Review analysis <ArrowRight size={15} /></Button></div>}
          {result && <section className="card dashboard-empty" aria-label="Project journey"><h2>Your project journey</h2><p>Review the evidence, explore potential impact and clarify decisions. Save your project to create scenarios and request scope review.</p><div className="request-actions project-controls">{([['Requirements', '1 · Evidence'], ['ImpactGraph', '2 · Impact'], ['ClarifyLoop', '3 · Clarify'], ['ScopeTwin', '4 · Scenarios'], ['ScopeGate', '5 · Readiness'], ['ScopeLock', '6 · Review'], ['Project Brief', '7 · Brief']] as [Section, string][]).map(([destination, label]) => <Button key={destination} className="secondary" onClick={() => navigate(destination)}>{label}</Button>)}</div></section>}
          <div className="bottom-line"><span>BUILT FOR MORE CONFIDENT PROJECTS</span><span>ScopePilot © 2026</span></div>
        </> : section === 'ScopeLock' ? <ScopeLockOwner project={saved} dirty={hasUnsavedChanges} requirementCount={result?.requirements.length ?? 0} /> : section === 'ScopeTwin' && result ? <Suspense fallback={<div className="feedback" role="status">Loading scenario workspace…</div>}><ScopeTwin project={saved} data={result} demo={demo} dirty={hasUnsavedChanges} onApply={applyScenario} onDraftChange={setScenarioDraftDirty} /></Suspense> : section === 'ScopeGate' && result ? <ScopeGate data={result} demo={demo} criteria={criteria} onChange={setCriteria} onNavigate={navigate} /> : section === 'Requirements' && result ? <Dashboard key={result.original_request + String(demo)} data={result} demo={demo} onOverview={() => navigate('Overview')} onClarify={() => navigate('ClarifyLoop')} /> : section === 'ImpactGraph' && result ? <Suspense fallback={<div className="feedback" role="status">Loading ImpactGraph…</div>}><ImpactGraph data={result} demo={demo} /></Suspense> : section === 'Project Brief' && result ? null : section === 'ClarifyLoop' && result ? <ClarifyLoop data={result} demo={demo} questionLabels={questionLabels} onApply={next => { rememberQuestions(next); setResult(next) }} /> : <div className="placeholder-page"><div className="eyebrow"><span /> WORKSPACE</div><h1>{section}<span>.</span></h1><p>Analyze a request or load the example to get started.</p><Card className="empty-state"><div className="empty-icon"><Waypoints size={23} /></div><div><strong>No analysis yet.</strong><p>Start with a project request.</p></div><Button className="secondary" onClick={() => navigate('Overview')}>Go to Overview <ArrowRight size={15} /></Button></Card></div>}
        {result && <div hidden={section !== 'Project Brief'}><ProjectBrief key={workspaceVersion} data={result} demo={demo} initialBrief={briefDraft} onBriefChange={setBriefDraft} onChecklistChange={(id, completed) => setResult(current => current ? { ...current, deliverables_checklist: current.deliverables_checklist.map(d => d.id === id ? { ...d, completed } : d) } : current)} /></div>}
        </div>
      </div>
    </main>
  </div>
}
export default function AppRoot() {
  const [review, setReview] = useState(() => /^#review=([a-f\d-]{36})\.([A-Za-z0-9_-]+)$/i.exec(window.location.hash))
  useEffect(() => {
    const handleHash = () => setReview(/^#review=([a-f\d-]{36})\.([A-Za-z0-9_-]+)$/i.exec(window.location.hash))
    window.addEventListener('hashchange', handleHash)
    return () => window.removeEventListener('hashchange', handleHash)
  }, [])
  useEffect(() => { if (review) window.history.replaceState(null, '', window.location.pathname + window.location.search) }, [review])
  return review ? <ScopeLockReviewer id={review[1]} token={review[2]} /> : <App />
}
