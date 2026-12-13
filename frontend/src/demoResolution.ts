import { traverse } from './graph.ts'
import type { AnalysisResponse } from './types/api'

/** Explicit human demo action: no AI or inferred wording is used. */
export function resolveDemoDecision(data: AnalysisResponse, questionId: string, requirementId: string, answerId: string, allowRevision = false): AnalysisResponse {
  const question = data.clarification_questions.find(q => q.id === questionId)
  const requirement = data.requirements.find(r => r.id === requirementId)
  const answer = data.clarification_history.find(a => a.id === answerId && a.question_id === questionId)
  if (!question || !requirement || (requirement.status === 'confirmed' && !allowRevision) || !answer || !answer.answer.trim()) throw new Error('Choose an open question, a suitable requirement, and a recorded answer. Explicit approval is required to revise confirmed scope.')
  const quote = answer.answer.trim()
  const evidence = [...requirement.evidence]
  if (!evidence.some(e => e.source_type === 'clarification' && e.source_id === answer.id && e.quote === quote)) evidence.push({ source_type: 'clarification', source_id: answer.id, quote })
  const remaining = data.clarification_questions.filter(q => q.id !== questionId)
  const removeDecision = !remaining.some(q => q.decision_node_id === question.decision_node_id)
  const graph = {
    nodes: data.dependency_graph.nodes.filter(n => !removeDecision || n.id !== question.decision_node_id),
    edges: data.dependency_graph.edges.filter(e => !removeDecision || (e.source !== question.decision_node_id && e.target !== question.decision_node_id)),
  }
  const questions = remaining.map(q => {
    const reach = traverse(graph, q.decision_node_id).nodes
    const count = graph.nodes.filter(n => n.type === 'component' && reach.has(n.id)).length
    return { ...q, reachable_affected_components: count, priority: 2 * q.criticality + Math.min(5, count) }
  }).sort((a, b) => b.priority - a.priority || a.id.localeCompare(b.id))
  const warning = requirement.status === 'confirmed'
    ? 'Demo: a person explicitly revised a previously confirmed requirement. Earlier evidence remains in history; review potential contradictions and the brief. No AI verified this revision.'
    : 'Demo: a person manually matched a recorded answer to a requirement. No AI verified the interpretation; review the brief and earlier notes.'
  return {
    ...data,
    requirements: data.requirements.map(r => r.id === requirementId ? { ...r, description: quote, status: 'confirmed', evidence } : r),
    dependency_graph: graph,
    clarification_questions: questions,
    warnings: data.warnings.includes(warning) ? data.warnings : [...data.warnings, warning],
  }
}
