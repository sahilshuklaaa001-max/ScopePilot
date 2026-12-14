import { useEffect, useState } from 'react'
import { api } from './services/api'
import type { ApprovedBaseline, ReviewAction, ReviewLink, ReviewView } from './types/api'

function message(error: unknown) { return error instanceof Error ? error.message : 'The request could not be completed.' }

export function ScopeLockOwner({ project, dirty, requirementCount }: { project: { id: string; version: number } | null; dirty: boolean; requirementCount: number }) {
  const [links, setLinks] = useState<ReviewLink[]>([])
  const [baselines, setBaselines] = useState<ApprovedBaseline[]>([])
  const [shareUrl, setShareUrl] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  useEffect(() => {
    let active = true
    setLinks([]); setBaselines([]); setShareUrl(''); setNotice('')
    if (project) Promise.all([api.listReviews(project.id), api.listBaselines(project.id)]).then(([reviews, approved]) => { if (active) { setLinks(reviews); setBaselines(approved) } }).catch(e => { if (active) setNotice(message(e)) })
    return () => { active = false }
  }, [project?.id, project?.version])
  async function create() {
    if (!project || dirty || busy) return
    setBusy(true); setNotice('')
    try {
      const link = await api.createReview(project.id, project.version)
      setShareUrl(`${window.location.origin}${window.location.pathname}#review=${encodeURIComponent(link.id)}.${encodeURIComponent(link.token)}`)
      setLinks(await api.listReviews(project.id))
      setNotice('Review link created for this saved version. Copy it now; the secret will not be shown again.')
    } catch (e) { setNotice(message(e)) } finally { setBusy(false) }
  }
  async function act(link: ReviewLink, action: 'revoke' | 'baseline') {
    if (!project || busy) return
    setBusy(true); setNotice('')
    try {
      if (action === 'revoke') await api.revokeReview(project.id, link.id)
      else await api.approveBaseline(project.id, link.id)
      setNotice(action === 'revoke' ? 'Review link revoked.' : 'This version is recorded as an approved baseline.')
      setLinks(await api.listReviews(project.id))
      setBaselines(await api.listBaselines(project.id))
    } catch (e) { setNotice(message(e)) } finally { setBusy(false) }
  }
  return <div className="dashboard"><div className="dashboard-heading"><div><div className="eyebrow"><span /> SCOPE REVIEW</div><h1>ScopeLock<span>.</span></h1><p>Share a saved version for review and record explicit approvals.</p></div></div>
    {!project ? <div className="card dashboard-empty">Save a project before creating a review link.</div> : <>
      <p className="impact-note">Links expire after 72 hours. Anyone holding a link can review its shared version. Send it only to the intended reviewer.</p>
      {dirty && <p className="impact-note">Save your changes before sharing a new review or approving a baseline.</p>}
      <button className="button primary" disabled={busy || dirty} onClick={create}>Create review link for version {project.version}</button>
      <section className="dashboard-section"><h2>Approved baselines</h2>{baselines.length ? <div className="baseline-grid">{baselines.map(b => <article className="card baseline-card" key={b.id}><span className="baseline-label">APPROVED BASELINE</span><h3>Version {b.version_number}</h3><p>Approved {new Date(b.created_at).toLocaleString()}</p><small>Inspect this immutable snapshot in Version history.</small></article>)}</div> : <div className="card lock-guidance"><strong>Turn agreement into a baseline</strong><p>Create a review link, invite the client to review each requirement, then record an approved baseline.</p></div>}</section>
      {shareUrl && <div className="card dashboard-empty"><label htmlFor="review-link">Private review link — copy it now</label><textarea id="review-link" readOnly value={shareUrl} /><button className="button secondary" onClick={() => void navigator.clipboard.writeText(shareUrl).then(() => setNotice('Review link copied.')).catch(() => setNotice('Copy failed; select the link and copy it manually.'))}>Copy review link</button></div>}
      {links.length === 0 ? <p>No review links yet.</p> : <section className="dashboard-section"><h2>Review activity</h2><div className="lock-timeline">{links.map(link => <article className="card dashboard-empty lock-event" key={link.id}><strong>{link.revoked_at ? 'Revoked' : 'Review link'} · Expires {new Date(link.expires_at).toLocaleString()}</strong><p>{link.actions.filter(a => a.action === 'approve').length} approvals · {link.actions.filter(a => a.action === 'request_revision').length} revision requests</p><p className="muted">Current workspace has {requirementCount} requirements. This link may refer to an earlier version.</p>{link.actions.map(a => <p key={a.id}>{a.requirement_id}: {a.action === 'approve' ? 'Approved' : `Revision requested — ${a.comment}`}</p>)}<div className="request-actions"><button className="button secondary" disabled={busy || !!link.revoked_at} onClick={() => { if (window.confirm('Revoke this review link? It will stop working.')) void act(link, 'revoke') }}>Revoke link</button><button className="button secondary" disabled={busy || dirty} onClick={() => { if (window.confirm('Record the reviewed version as an approved baseline?')) void act(link, 'baseline') }}>Approve baseline</button></div></article>)}</div></section>}
    </>}{notice && <p className="feedback" role="status">{notice}</p>}</div>
}

export function ScopeLockReviewer({ id, token }: { id: string; token: string }) {
  const [view, setView] = useState<ReviewView | null>(null)
  const [busy, setBusy] = useState(true)
  const [notice, setNotice] = useState('')
  const [comments, setComments] = useState<Record<string, string>>({})
  async function load() { setBusy(true); setNotice(''); try { setView(await api.getReview(id, token)) } catch (e) { setNotice(message(e)) } finally { setBusy(false) } }
  useEffect(() => { void load() }, [id, token])
  async function submit(requirement_id: string, action: ReviewAction['action']) {
    if (busy) return
    const comment = action === 'request_revision' ? (comments[requirement_id] || '').trim() : ''
    if (action === 'request_revision' && !comment) { setNotice('Explain the requested revision before submitting.'); return }
    setBusy(true); setNotice('')
    try { const result = await api.reviewAction(id, token, { requirement_id, action, comment }); setView(current => current ? { ...current, actions: [...current.actions.filter(a => a.requirement_id !== requirement_id), result] } : current); setNotice('Review action recorded.') }
    catch (e) { setNotice(message(e)) } finally { setBusy(false) }
  }
  return <main className="content dashboard"><div className="dashboard-heading"><div><div className="eyebrow"><span /> SCOPELOCK REVIEW</div><h1>Review project scope<span>.</span></h1><p>Review the exact shared project version. Your actions do not modify its contents. Reopen the original link if you refresh this page.</p></div></div>
    {busy && !view && <p role="status">Loading review…</p>}{notice && <p role="status" className="feedback">{notice}</p>}
    {!view && !busy && <button className="button secondary" onClick={() => void load()}>Retry</button>}
    {view && <><h2>{view.version.snapshot.analysis.project_title} · Version {view.version.number}</h2>{view.version.snapshot.is_demo && <p className="impact-note">DEMO DATA</p>}{view.version.snapshot.applied_scenario && <p className="impact-note">Applied scenario: {view.version.snapshot.applied_scenario.name}. These assumptions and modeled dependencies remain hypothetical, not confirmed scope: {view.version.snapshot.applied_scenario.assumptions.map(a => a.description).join(' · ')}</p>}{!view.is_current && <p className="impact-note">This is an older version. New review actions are disabled; ask the owner for a current link.</p>}<p>{view.version.snapshot.analysis.project_objective}</p><p>Expires {new Date(view.expires_at).toLocaleString()}</p>
      <section className="card review-progress"><div><span className="baseline-label">REVIEW PROGRESS</span><h2>{view.actions.filter(a => a.action === 'approve').length} / {view.version.snapshot.analysis.requirements.length} approved</h2><p>{view.actions.filter(a => a.action === 'request_revision').length} revision requests · Review each requirement below.</p></div><progress aria-label="Requirements approved" value={view.actions.filter(a => a.action === 'approve').length} max={Math.max(1, view.version.snapshot.analysis.requirements.length)} /></section><h2>Requirements</h2>{view.version.snapshot.analysis.requirements.map(requirement => { const existing = view.actions.find(a => a.requirement_id === requirement.id); return <article key={requirement.id} className="card dashboard-empty reviewer-requirement"><strong>{requirement.description}</strong><p>Status: {requirement.status}</p>{requirement.evidence.map((e, i) => <blockquote key={i}>“{e.quote}”</blockquote>)}{existing ? <p>Recorded: {existing.action === 'approve' ? 'Approved' : `Revision requested — ${existing.comment}`}</p> : <><label htmlFor={`comment-${requirement.id}`}>Revision explanation</label><textarea id={`comment-${requirement.id}`} value={comments[requirement.id] || ''} disabled={busy || !view.is_current} onChange={e => setComments({ ...comments, [requirement.id]: e.target.value })} /><div className="request-actions"><button className="button secondary" disabled={busy || !view.is_current || requirement.status !== 'confirmed'} onClick={() => void submit(requirement.id, 'approve')}>Approve requirement</button><button className="button secondary" disabled={busy || !view.is_current} onClick={() => void submit(requirement.id, 'request_revision')}>Request revision</button></div></>}</article> })}
      <h2>Shared brief</h2><label htmlFor="shared-brief">Brief for this version</label><textarea id="shared-brief" readOnly value={view.version.snapshot.editable_brief} />
    </>}
  </main>
}
