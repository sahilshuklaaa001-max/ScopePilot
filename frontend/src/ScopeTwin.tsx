import { useEffect, useState } from 'react'
import { Background, Controls, MarkerType, ReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { api } from './services/api'
import type { AnalysisResponse, DependencyGraph, GraphNode, ProjectVersion, Scenario, ScenarioAssumption, ScenarioComparison, VersionChanges } from './types/api'

function labels(nodes: GraphNode[]) { return nodes.map(n => n.label).join(', ') || 'None identified' }
function ScenarioGraph({ graph, original, decision }: { graph: DependencyGraph; original: DependencyGraph; decision: string }) {
  const reached = new Set<string>()
  const queue = decision ? [decision] : []
  while (queue.length) {
    const id = queue.shift()!
    for (const edge of graph.edges.filter(item => item.source === id)) {
      if (!reached.has(edge.target) && edge.target !== decision) { reached.add(edge.target); queue.push(edge.target) }
    }
  }
  const visible = graph.nodes
  const nodes = visible.map((node, index) => {
    const previous = original.nodes.find(item => item.id === node.id)
    const color = !previous ? '#2dd4bf' : previous.label !== node.label || previous.description !== node.description ? '#fbbf24' : node.id === decision ? '#a5b4fc' : reached.has(node.id) ? '#818cf8' : '#94a3b8'
    return { id: node.id, position: { x: (index % 3) * 240, y: Math.floor(index / 3) * 110 }, data: { label: `${node.label} · ${node.type}` }, style: { background: '#18273a', color: '#e2e8f0', border: `1px solid ${color}`, width: 190, padding: 12 } }
  })
  const ids = new Set(visible.map(node => node.id))
  const edges = graph.edges.filter(edge => ids.has(edge.source) && ids.has(edge.target)).map(edge => ({ id: edge.id, source: edge.source, target: edge.target, markerEnd: { type: MarkerType.ArrowClosed, color: '#94a3b8' }, style: { stroke: '#94a3b8' } }))
  const removed = original.nodes.filter(node => node.type === 'component' && !graph.nodes.some(item => item.id === node.id))
  return <div><h3>Dependency preview</h3><p>Directed connections shown are present in this scenario. Teal: added · Amber: modified · Indigo: selected decision or reachable impact · Slate: unchanged. Paths are potential, not confirmed.</p>{nodes.length ? <div className="twin-graph"><ReactFlow nodes={nodes} edges={edges} fitView nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} minZoom={0.1}><Background /><Controls showInteractive={false} /></ReactFlow></div> : <p>No nodes to preview. Add a potential component below.</p>}{removed.length > 0 && <p>Removed from scenario: {labels(removed)}</p>}</div>
}
function Counts({ title, changes }: { title: string; changes: VersionChanges }) {
  const text = (item: Record<string, unknown>) => String(item.label ?? item.description ?? item.explanation ?? item.id)
  return <section><h4>{title}</h4>{!changes.added.length && !changes.removed.length && !changes.modified.length && <p>No changes.</p>}{changes.added.map(n => <p className="scenario-added" key={`a-${n.id}`}>Added: {text(n)}</p>)}{changes.removed.map(n => <p className="scenario-removed" key={`r-${n.id}`}>Removed: {text(n)}</p>)}{changes.modified.map(({before, after}) => <div key={`m-${before.id}`}><p>Changed: {text(before)} → {text(after)}</p><details><summary>Inspect full change</summary><pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{JSON.stringify({ before, after }, null, 2)}</pre></details></div>)}</section>
}

export function ScopeTwin({ project, data, demo, dirty, onApply, onDraftChange }: { project: { id: string; version: number } | null; data: AnalysisResponse; demo: boolean; dirty: boolean; onApply: (version: ProjectVersion) => void; onDraftChange: (dirty: boolean) => void }) {
  const [graph, setGraph] = useState<DependencyGraph>(() => structuredClone(data.dependency_graph))
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [name, setName] = useState('')
  const [assumptions, setAssumptions] = useState<ScenarioAssumption[]>([])
  const [decision, setDecision] = useState('')
  const [hypothesis, setHypothesis] = useState('')
  const [componentLabel, setComponentLabel] = useState('')
  const [componentDescription, setComponentDescription] = useState('')
  const [source, setSource] = useState('')
  const [target, setTarget] = useState('')
  const [explanation, setExplanation] = useState('')
  const [left, setLeft] = useState('')
  const [right, setRight] = useState('')
  const [comparison, setComparison] = useState<ScenarioComparison | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const decisions = data.dependency_graph.nodes.filter(n => n.type === 'decision')
  const selectedDecision = decisions.some(n => n.id === decision) ? decision : decisions[0]?.id || ''
  const sourceId = graph.nodes.some(n => n.id === source) ? source : graph.nodes[0]?.id || ''
  const targetId = graph.nodes.some(n => n.id === target) ? target : graph.nodes[1]?.id || ''
  const scenarioHasDraft = !!name.trim() || !!hypothesis.trim() || !!componentLabel.trim() || !!componentDescription.trim() || !!explanation.trim() || assumptions.length > 0 || JSON.stringify(graph) !== JSON.stringify(data.dependency_graph)
  useEffect(() => {
    onDraftChange(scenarioHasDraft)
  }, [scenarioHasDraft, onDraftChange])
  useEffect(() => () => onDraftChange(false), [onDraftChange])
  useEffect(() => { setGraph(structuredClone(data.dependency_graph)); setAssumptions([]); setComparison(null) }, [data])
  useEffect(() => {
    let active = true
    setScenarios([]); setNotice('')
    if (project) api.listScenarios(project.id).then(items => { if (active) setScenarios(items) }).catch(e => { if (active) setNotice(e instanceof Error ? e.message : 'Could not load scenarios.') })
    return () => { active = false }
  }, [project?.id, project?.version])
  function addAssumption() {
    if (!selectedDecision || !hypothesis.trim()) { setNotice('Choose a decision and describe an assumption.'); return }
    if (assumptions.some(a => a.decision_id === selectedDecision)) { setNotice('This decision already has an assumption in this scenario.'); return }
    setAssumptions([...assumptions, { decision_id: selectedDecision, description: hypothesis.trim() }]); setHypothesis(''); setNotice('')
  }
  function addComponent() {
    if (!componentLabel.trim() || !componentDescription.trim()) { setNotice('Add both a component name and description.'); return }
    setGraph({ ...graph, nodes: [...graph.nodes, { id: `component-${crypto.randomUUID()}`, type: 'component', label: componentLabel.trim(), description: componentDescription.trim() }] }); setComponentLabel(''); setComponentDescription(''); setNotice('')
  }
  function addRelationship() {
    if (!sourceId || !targetId || sourceId === targetId || !explanation.trim()) { setNotice('Choose two different nodes and explain the potential relationship.'); return }
    if (graph.edges.some(e => e.source === sourceId && e.target === targetId)) { setNotice('That directed relationship already exists.'); return }
    setGraph({ ...graph, edges: [...graph.edges, { id: `edge-${crypto.randomUUID()}`, source: sourceId, target: targetId, explanation: explanation.trim() }] }); setExplanation(''); setNotice('')
  }
  async function save() {
    if (!project || dirty || busy) return
    if (!name.trim() || !assumptions.length) { setNotice('Name the scenario and add at least one decision assumption.'); return }
    setBusy(true); setNotice('')
    try { const created = await api.createScenario(project.id, { base_version: project.version, name: name.trim(), assumptions, graph }); setScenarios([created, ...scenarios]); setName(''); setAssumptions([]); setGraph(structuredClone(data.dependency_graph)); setNotice('Scenario saved separately; the project has not changed.') }
    catch (e) { setNotice(e instanceof Error ? e.message : 'Could not save the scenario.') } finally { setBusy(false) }
  }
  async function compare() {
    if (!project || !left || !right || busy) return
    setBusy(true); setNotice('')
    try { setComparison(await api.compareScenarios(project.id, left, right)) }
    catch (e) { setNotice(e instanceof Error ? e.message : 'Could not compare scenarios.') } finally { setBusy(false) }
  }
  async function apply(scenario: Scenario) {
    if (!project || dirty || busy || scenario.base_version !== project.version) return
    if (!window.confirm(`Apply this hypothetical graph as a new project version? The assumptions remain unconfirmed and the brief will be preserved.${scenarioHasDraft ? ' Your unsaved scenario draft will be lost.' : ''}`)) return
    setBusy(true); setNotice('')
    try { onApply(await api.applyScenario(project.id, scenario.id, project.version)) }
    catch (e) { setNotice(e instanceof Error ? e.message : 'Could not apply the scenario.') } finally { setBusy(false) }
  }
  return <div className="dashboard"><div className="dashboard-heading"><div><div className="eyebrow"><span /> WHAT-IF WORKSPACE</div><h1>ScopeTwin<span>.</span></h1><p>Compare hypothetical decisions without changing your saved project.</p></div><span className={`badge badge-${demo ? 'amber' : 'teal'}`}>{demo ? 'DEMO DATA' : 'WORKSPACE'}</span></div>
    <p className="impact-note">All assumptions and relationships here are potential, not confirmed scope. Graph reachability models possible consequences; it does not prove implementation impact.</p>
    {!project ? <div className="card dashboard-empty">Save this project before creating scenarios.</div> : <>
      {dirty && <p className="impact-note">Save current changes before creating or applying a scenario.</p>}
      <section className="dashboard-section twin-visual"><ScenarioGraph graph={graph} original={data.dependency_graph} decision={selectedDecision} /></section><section className="dashboard-section"><h2>Create an independent scenario</h2><p>Based on saved version {project.version}. Edit this graph explicitly; no relationships are generated automatically.</p>
        <button className="button secondary" onClick={() => { if (window.confirm('Reset this scenario draft to the saved project graph?')) { setGraph(structuredClone(data.dependency_graph)); setAssumptions([]); setName(''); setHypothesis(''); setComponentLabel(''); setComponentDescription(''); setExplanation(''); setNotice('Scenario draft reset.') } }}>Reset scenario draft</button>
        <label htmlFor="scenario-name">Scenario name</label><input id="scenario-name" value={name} onChange={e => setName(e.target.value)} maxLength={160} />
        <div className="filter-row"><label>Decision<select value={selectedDecision} onChange={e => setDecision(e.target.value)}>{decisions.map(n => <option key={n.id} value={n.id}>{n.label}</option>)}</select></label></div><label htmlFor="scenario-assumption">Hypothetical assumption</label><textarea id="scenario-assumption" value={hypothesis} onChange={e => setHypothesis(e.target.value)} /><button className="button secondary" disabled={!selectedDecision} onClick={addAssumption}>Add assumption</button>
        {assumptions.map(a => <p key={a.decision_id}>{decisions.find(n => n.id === a.decision_id)?.label}: {a.description} <button className="button secondary" onClick={() => setAssumptions(assumptions.filter(item => item.decision_id !== a.decision_id))}>Remove assumption</button></p>)}
        {!decisions.length && <p>No decisions are available to model in this version.</p>}
      </section>
      <section className="dashboard-section"><h2>Potential components</h2><p>Expand a component to edit it. Removing one also removes its scenario relationships.</p>{graph.nodes.filter(n => n.type === 'component').map(n => <details className="card twin-component" key={n.id}><summary>{n.label} <span>Potential component</span></summary><label htmlFor={`node-${n.id}`}>Component name</label><input id={`node-${n.id}`} value={n.label} onChange={e => setGraph({ ...graph, nodes: graph.nodes.map(item => item.id === n.id ? { ...item, label: e.target.value } : item) })} /><label htmlFor={`desc-${n.id}`}>Description</label><textarea id={`desc-${n.id}`} value={n.description} onChange={e => setGraph({ ...graph, nodes: graph.nodes.map(item => item.id === n.id ? { ...item, description: e.target.value } : item) })} /><button className="button secondary" onClick={() => setGraph({ nodes: graph.nodes.filter(item => item.id !== n.id), edges: graph.edges.filter(edge => edge.source !== n.id && edge.target !== n.id) })}>Remove component from scenario</button></details>)}
        <details className="twin-add"><summary>Add a potential component</summary><label htmlFor="component-name">New component name</label><input id="component-name" value={componentLabel} onChange={e => setComponentLabel(e.target.value)} /><label htmlFor="component-description">New component description</label><textarea id="component-description" value={componentDescription} onChange={e => setComponentDescription(e.target.value)} /><button className="button secondary" onClick={addComponent}>Add potential component</button></details>
      </section>
      <details className="dashboard-section twin-advanced"><summary>Advanced: edit {graph.edges.length} directed relationships</summary>{graph.edges.map(edge => <div key={edge.id} className="card dashboard-empty"><p>{graph.nodes.find(n => n.id === edge.source)?.label} → {graph.nodes.find(n => n.id === edge.target)?.label}: {edge.explanation}</p><button className="button secondary" onClick={() => setGraph({ ...graph, edges: graph.edges.filter(item => item.id !== edge.id) })}>Remove relationship</button></div>)}<div className="filter-row"><label>From<select value={sourceId} onChange={e => setSource(e.target.value)}>{graph.nodes.map(n => <option key={n.id} value={n.id}>{n.label}</option>)}</select></label><label>To<select value={targetId} onChange={e => setTarget(e.target.value)}>{graph.nodes.map(n => <option key={n.id} value={n.id}>{n.label}</option>)}</select></label></div><label htmlFor="relationship-explanation">Why could this relationship exist?</label><textarea id="relationship-explanation" value={explanation} onChange={e => setExplanation(e.target.value)} /><button className="button secondary" onClick={addRelationship}>Add potential relationship</button></details><div className="request-actions"><button className="button primary" disabled={dirty || busy || !decisions.length} onClick={() => void save()}>{busy ? 'Working…' : 'Save scenario'}</button></div>
      <section className="dashboard-section"><h2>Saved scenarios</h2>{!scenarios.length && <p>No scenarios saved yet.</p>}{scenarios.map(s => <article className="card dashboard-empty" key={s.id}><h3>{s.name} · Based on version {s.base_version}</h3>{s.assumptions.map(a => <p key={a.decision_id}>Assumption: {a.description}</p>)}<p>Dependency readiness: {s.report.dependency_readiness_before} → {s.report.dependency_readiness_after} (change {s.report.dependency_readiness_delta}). This is a heuristic, not a probability.</p><Counts title="Potential components" changes={s.report.changes.components} /><Counts title="Potential relationships" changes={s.report.changes.relationships} />{s.report.impacts.map(i => <div key={i.decision_id}><strong>{i.assumption}</strong><p>Direct potential impacts: {labels(i.scenario.direct)}</p><p>Indirect potential impacts: {labels(i.scenario.indirect)}</p></div>)}<button className="button secondary" disabled={busy || dirty || s.base_version !== project.version} onClick={() => void apply(s)}>Apply as new version</button>{s.base_version !== project.version && <p>Based on an older version; create a new scenario to apply it.</p>}</article>)}</section>
      {scenarios.length > 1 && <section className="dashboard-section"><h2>Compare scenarios</h2><div className="filter-row"><label>First scenario<select value={left} onChange={e => setLeft(e.target.value)}><option value="">Select</option>{scenarios.map(s => <option key={s.id} value={s.id}>{s.name} · version {s.base_version}</option>)}</select></label><label>Second scenario<select value={right} onChange={e => setRight(e.target.value)}><option value="">Select</option>{scenarios.map(s => <option key={s.id} value={s.id}>{s.name} · version {s.base_version}</option>)}</select></label></div><button className="button secondary" disabled={!left || !right || busy} onClick={() => void compare()}>Compare scenarios</button>{comparison && <div><h3>{comparison.left.name} → {comparison.right.name}</h3><Counts title="Component changes" changes={comparison.changes.components} /><Counts title="Relationship changes" changes={comparison.changes.relationships} /><p>Dependency readiness: {comparison.left.report.dependency_readiness_after} → {comparison.right.report.dependency_readiness_after}</p><div className="twin-comparison">{[comparison.left, comparison.right].map((s, index) => <section className="card dashboard-empty" key={`${s.id}-${index}`}><h4>{s.name}: assumptions and potential impact</h4>{s.report.impacts.map(i => <div key={i.decision_id}><p>Assumption: {i.assumption}</p><p>Direct: {labels(i.scenario.direct)}</p><p>Indirect: {labels(i.scenario.indirect)}</p></div>)}</section>)}</div></div>}</section>}
    </>}{notice && <p className="feedback" role="status">{notice}</p>}</div>
}
