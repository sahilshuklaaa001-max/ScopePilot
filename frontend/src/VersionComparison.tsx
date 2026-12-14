import type { VersionDiff, VersionItem } from './types/api'

function label(item: VersionItem) {
  const main = item.description ?? item.question ?? item.label ?? item.explanation ?? item.id
  const status = item.status ? ` (${String(item.status)})` : ''
  const completion = typeof item.completed === 'boolean' ? ` (${item.completed ? 'checked' : 'not checked'})` : ''
  const endpoints = item.source && item.target ? ` [${String(item.source)} → ${String(item.target)}]` : ''
  return `${String(main)}${status}${completion}${endpoints}`
}

export function VersionComparison({ diff }: { diff: VersionDiff }) {
  const sections = [
    ['Requirements', diff.requirements], ['Questions', diff.questions], ['Graph nodes', diff.nodes],
    ['Graph edges', diff.edges], ['Deliverables', diff.deliverables], ['Acceptance criteria', diff.acceptance_criteria],
  ] as const
  return <div className="version-comparison" aria-label="Version comparison"><h3>Changes compared with the current version</h3>
    <div className="version-grid">{sections.map(([name, changes]) => <section className="card version-change" key={name}><h4>{name}</h4>
      {!changes.added.length && !changes.removed.length && !changes.modified.length && <p>No changes.</p>}
      {changes.added.map(item => <p key={`a-${item.id}`}>Added: {label(item)}</p>)}
      {changes.removed.map(item => <p key={`r-${item.id}`}>Removed: {label(item)}</p>)}
      {changes.modified.map(({ before, after }) => <div key={`m-${before.id}`}><p>Changed: {label(before)} → {label(after)}</p><details><summary>Inspect complete changes, including evidence</summary><pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{JSON.stringify({ before, after }, null, 2)}</pre></details></div>)}
    </section>)}</div>
    <p>Objective: {diff.objective_changed ? 'changed' : 'unchanged'} · Edited brief: {diff.brief_changed ? 'changed' : 'unchanged'} · Clarification history: {diff.clarification_history_changed ? 'changed' : 'unchanged'}</p>
  </div>
}
