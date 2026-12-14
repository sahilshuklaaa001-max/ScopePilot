import sample from '../../../docs/sample-response.json'
import type { AnalysisResponse, AnalyzeRequest, ClarifyRequest, ErrorResponse, HealthResponse, ProjectSnapshot, ProjectVersion, CreatedProject, ReviewAction, ReviewLink, ReviewView, VersionDiff, ApprovedBaseline, AcceptanceCriterion, ReadinessResult, Scenario, ScenarioAssumption, ScenarioComparison, DependencyGraph } from '../types/api'

// This is the shared fixture, not the result of analyzing user input.
export const demoAnalysis: AnalysisResponse = sample as AnalysisResponse
const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

async function request<T>(path: string, body?: unknown, reviewToken?: string): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${apiBase}${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      credentials: 'include',
      headers: { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }), ...(reviewToken ? { 'X-Review-Token': reviewToken } : {}) },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    })
  } catch (cause) {
    if (cause instanceof TypeError) throw new Error('Could not reach the service. Check the connection and try again.')
    throw cause
  }
  if (!response.ok) {
    const error = await response.json().catch(() => null) as ErrorResponse | null
    throw new Error(error?.error?.message || 'The service could not complete the request.')
  }
  return response.json() as Promise<T>
}

export const api = {
  health: () => request<HealthResponse>('/health'),
  analyze: (body: AnalyzeRequest) => request<AnalysisResponse>('/api/analyze', body),
  clarify: (body: ClarifyRequest) => request<AnalysisResponse>('/api/clarify', body),
  createProject: (body: ProjectSnapshot) => request<CreatedProject>('/api/projects', body),
  getProject: (id: string) => request<ProjectVersion>(`/api/projects/${encodeURIComponent(id)}`),
  getProjectVersions: (id: string) => request<ProjectVersion[]>(`/api/projects/${encodeURIComponent(id)}/versions`),
  compareVersions: (id: string, from: number, to: number) => request<VersionDiff>(`/api/projects/${encodeURIComponent(id)}/compare?from_version=${from}&to_version=${to}`),
  reopenDecision: (id: string, expected_version: number, source_version: number, question_id: string) => request<ProjectVersion>(`/api/projects/${encodeURIComponent(id)}/reopen-decision`, { expected_version, source_version, question_id }),
  readiness: (analysis: AnalysisResponse, acceptance_criteria: AcceptanceCriterion[]) => request<ReadinessResult>('/api/readiness', { analysis, acceptance_criteria }),
  createScenario: (id: string, body: { base_version: number; name: string; assumptions: ScenarioAssumption[]; graph: DependencyGraph }) => request<Scenario>(`/api/projects/${encodeURIComponent(id)}/scenarios`, body),
  listScenarios: (id: string) => request<Scenario[]>(`/api/projects/${encodeURIComponent(id)}/scenarios`),
  compareScenarios: (id: string, left: string, right: string) => request<ScenarioComparison>(`/api/projects/${encodeURIComponent(id)}/scenarios/${encodeURIComponent(left)}/compare/${encodeURIComponent(right)}`),
  applyScenario: (id: string, scenario: string, expected_version: number) => request<ProjectVersion>(`/api/projects/${encodeURIComponent(id)}/scenarios/${encodeURIComponent(scenario)}/apply`, { expected_version }),
  saveProject: (id: string, expected_version: number, snapshot: ProjectSnapshot) => request<ProjectVersion>(`/api/projects/${encodeURIComponent(id)}/versions`, { expected_version, snapshot }),
  createReview: (id: string, version_number: number) => request<{ id: string; token: string; expires_at: string }>(`/api/projects/${encodeURIComponent(id)}/review-links`, { version_number, expires_in_hours: 72 }),
  listReviews: (id: string) => request<ReviewLink[]>(`/api/projects/${encodeURIComponent(id)}/review-links`),
  listBaselines: (id: string) => request<ApprovedBaseline[]>(`/api/projects/${encodeURIComponent(id)}/baselines`),
  revokeReview: (id: string, link: string) => request<{ revoked: boolean }>(`/api/projects/${encodeURIComponent(id)}/review-links/${encodeURIComponent(link)}/revoke`, {}),
  approveBaseline: (id: string, link: string) => request<{ id: string }>(`/api/projects/${encodeURIComponent(id)}/review-links/${encodeURIComponent(link)}/baseline`, {}),
  getReview: (id: string, token: string) => request<ReviewView>(`/api/reviews/${encodeURIComponent(id)}`, undefined, token),
  reviewAction: (id: string, token: string, body: { requirement_id: string; action: 'approve' | 'request_revision'; comment: string }) => request<ReviewAction>(`/api/reviews/${encodeURIComponent(id)}/actions`, body, token),
}
