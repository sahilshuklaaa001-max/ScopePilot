import sample from '../../../docs/sample-response.json'
import type { AnalysisResponse, AnalyzeRequest, ClarifyRequest, ErrorResponse, HealthResponse } from '../types/api'

// This is the shared fixture, not the result of analyzing user input.
export const demoAnalysis: AnalysisResponse = sample as AnalysisResponse
const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${apiBase}${path}`, body === undefined ? undefined : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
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
}
