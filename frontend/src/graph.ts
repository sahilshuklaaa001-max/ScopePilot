import type { DependencyGraph } from './types/api'

export function safeGraph(graph: DependencyGraph) {
  const ids = new Set<string>()
  const nodes = graph.nodes.filter(n => { if (ids.has(n.id)) return false; ids.add(n.id); return true })
  const edgeIds = new Set<string>()
  const edges = graph.edges.filter(e => {
    if (edgeIds.has(e.id) || !ids.has(e.source) || !ids.has(e.target) || e.source === e.target) return false
    edgeIds.add(e.id); return true
  })
  return { nodes, edges, omitted: graph.nodes.length - nodes.length + graph.edges.length - edges.length }
}
export function traverse(graph: DependencyGraph, start: string) {
  const nodes = new Set<string>(), edges = new Set<string>()
  if (!graph.nodes.some(n => n.id === start)) return { nodes, edges }
  const outgoing = new Map<string, typeof graph.edges>()
  for (const e of graph.edges) outgoing.set(e.source, [...(outgoing.get(e.source) || []), e])
  nodes.add(start)
  const queue = [start]
  for (let i = 0; i < queue.length; i++) for (const e of outgoing.get(queue[i]) || []) {
    edges.add(e.id)
    if (!nodes.has(e.target)) { nodes.add(e.target); queue.push(e.target) }
  }
  return { nodes, edges }
}
export function layout(graph: DependencyGraph) {
  const incoming = new Set(graph.edges.map(e => e.target))
  const levels = new Map<string, number>()
  const queue = graph.nodes.filter(n => !incoming.has(n.id)).map(n => n.id)
  queue.forEach(id => levels.set(id, 0))
  const visit = () => { for (let i = 0; i < queue.length; i++) {
    const id = queue[i]
    for (const e of graph.edges) if (e.source === id && !levels.has(e.target)) {
      levels.set(e.target, (levels.get(id) || 0) + 1); queue.push(e.target)
    }
  } }
  visit()
  for (const n of graph.nodes) if (!levels.has(n.id)) { levels.set(n.id, 0); queue.length = 0; queue.push(n.id); visit() }
  const rows = new Map<number, number>()
  return new Map(graph.nodes.map(n => { const level = levels.get(n.id) || 0; const row = rows.get(level) || 0; rows.set(level, row + 1); return [n.id, { x: level * 340, y: row * 155 }] }))
}
