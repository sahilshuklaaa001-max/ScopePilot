export interface HealthResponse { status: 'ok' }
export interface ErrorResponse { error: { code: string; message: string } }
export interface AnalyzeRequest { original_request: string }
export interface Answer { id: string; question_id: string; answer: string }
export interface ClarifyRequest { previous_analysis: AnalysisResponse; answers: Answer[] }
export interface Evidence { source_type: 'original_request' | 'clarification'; source_id: string; quote: string }
export interface Requirement { id: string; description: string; status: 'confirmed' | 'unclear' | 'missing'; evidence: Evidence[] }
export interface GraphNode { id: string; type: 'decision' | 'component'; label: string; description: string }
export interface GraphEdge { id: string; source: string; target: string; explanation: string }
export interface DependencyGraph { nodes: GraphNode[]; edges: GraphEdge[] }
export interface ClarificationQuestion { id: string; question: string; decision_node_id: string; criticality: 1 | 2 | 3; reachable_affected_components: number; priority: number }
export interface Deliverable { id: string; description: string; completed: boolean }
export interface AnalysisResponse {
  original_request: string
  project_title: string
  project_objective: string
  requirements: Requirement[]
  dependency_graph: DependencyGraph
  clarification_questions: ClarificationQuestion[]
  deliverables_checklist: Deliverable[]
  project_brief: string
  warnings: string[]
  clarification_history: Answer[]
}

export interface AcceptanceCriterion { id: string; requirement_id: string; description: string; origin: 'owner_suggested' | 'client_confirmed'; evidence: Evidence | null }
export interface ReadinessDimension { key: string; label: string; score: number; weight: number; explanation: string }
export interface ReadinessResult { score: number; dimensions: ReadinessDimension[]; blockers: string[]; recommendations: string[]; high_impact_decisions: { id: string; question: string; priority: number; affected_components: number }[]; unlinked_criterion_ids: string[] }
export interface ScenarioAssumption { decision_id: string; description: string }
export interface AppliedScenario { name: string; base_version: number; assumptions: ScenarioAssumption[] }
export interface ProjectSnapshot { analysis: AnalysisResponse; editable_brief: string; is_demo: boolean; question_labels: Record<string, string>; request_draft: string | null; acceptance_criteria: AcceptanceCriterion[]; applied_scenario: AppliedScenario | null }
export interface ProjectVersion { id: string; project_id: string; number: number; created_at: string; snapshot: ProjectSnapshot }
export interface CreatedProject { version: ProjectVersion }
export interface ReviewAction { id: string; requirement_id: string; action: 'approve' | 'request_revision'; comment: string; created_at: string }
export interface ReviewLink { id: string; version_id: string; created_at: string; expires_at: string; revoked_at: string | null; actions: ReviewAction[] }
export interface ReviewView { version: ProjectVersion; is_current: boolean; expires_at: string; actions: ReviewAction[] }
export interface ApprovedBaseline { id: string; version_id: string; version_number: number; review_link_id: string; created_at: string }
export type VersionItem = Record<string, unknown> & { id: string }
export interface VersionChanges { added: VersionItem[]; removed: VersionItem[]; modified: { before: VersionItem; after: VersionItem }[] }
export interface VersionDiff { requirements: VersionChanges; questions: VersionChanges; nodes: VersionChanges; edges: VersionChanges; deliverables: VersionChanges; acceptance_criteria: VersionChanges; objective_changed: boolean; brief_changed: boolean; clarification_history_changed: boolean }
export interface ScenarioReport { changes: { components: VersionChanges; relationships: VersionChanges }; impacts: { decision_id: string; assumption: string; base: { direct: GraphNode[]; indirect: GraphNode[] }; scenario: { direct: GraphNode[]; indirect: GraphNode[] } }[]; dependency_readiness_before: number; dependency_readiness_after: number; dependency_readiness_delta: number }
export interface Scenario { id: string; name: string; base_version: number; created_at: string; assumptions: ScenarioAssumption[]; graph: DependencyGraph; report: ScenarioReport }
export interface ScenarioComparison { left: Scenario; right: Scenario; changes: { components: VersionChanges; relationships: VersionChanges } }
