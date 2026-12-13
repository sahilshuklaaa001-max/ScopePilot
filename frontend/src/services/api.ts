import sample from '../../../docs/sample-response.json'
import type { AnalysisResponse, AnalyzeRequest, ClarifyRequest, ErrorResponse, HealthResponse, ProjectSnapshot, ProjectVersion, CreatedProject } from '../types/api'

// This is the shared fixture, not the result of analyzing user input.
export const demoAnalysis: AnalysisResponse = sample as AnalysisResponse
const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${apiBase}${path}`, {
    method: body === undefined ? 'GET' : 'POST',
    credentials: 'include',
    headers: { ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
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
  saveProject: (id: string, expected_version: number, snapshot: ProjectSnapshot) => request<ProjectVersion>(`/api/projects/${encodeURIComponent(id)}/versions`, { expected_version, snapshot }),
}
