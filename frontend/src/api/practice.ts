import { apiClient } from './client'
import type { PracticeTemplate, PracticeAction, PracticeSession, PracticeSubmission } from '@/types/practice'

export async function listPracticeTemplates(signal?: AbortSignal): Promise<PracticeTemplate[]> {
  return (await apiClient.get<PracticeTemplate[]>('/practice-templates', { signal })).data
}
export async function listPracticeSessions(projectId: number, page: number, signal?: AbortSignal): Promise<PracticeSession[]> {
  return (await apiClient.get<PracticeSession[]>(`/projects/${projectId}/practice-sessions`, { params: { offset: (page - 1) * 20, limit: 20 }, signal })).data
}
export async function getPracticeSession(id: string, signal?: AbortSignal): Promise<PracticeSession> {
  return (await apiClient.get<PracticeSession>(`/practice-sessions/${id}`, { signal })).data
}
export async function createPracticeSession(projectId: number, version: number, template: PracticeTemplate, requestKey: string): Promise<PracticeSession> {
  return (await apiClient.post<PracticeSession>(`/projects/${projectId}/practice-sessions`, {
    template_id: template.template_id, template_version: template.template_version,
    expected_context_version: version, request_key: requestKey,
  })).data
}
export async function submitPracticeAttempt(id: string, payload: PracticeSubmission): Promise<PracticeSession> {
  return (await apiClient.post<PracticeSession>(`/practice-sessions/${id}/attempts`, payload)).data
}
export async function performPracticeAction(id: string, action: PracticeAction, revision: number, key: string, attemptId?: string): Promise<PracticeSession> {
  return (await apiClient.post<PracticeSession>(`/practice-sessions/${id}/actions`, {
    action, expected_revision: revision, request_key: key, ...(attemptId ? { attempt_id: attemptId } : {}),
  }, { timeout: 180_000 })).data
}

export async function launchAssignmentPractice(assignmentId: number) {
  return (await apiClient.post<{ project_id: number; session_id: string }>(
    `/campus/assignments/${assignmentId}/practice-launch`,
  )).data
}

export async function launchPractice(projectId: number, community: boolean) {
  const prefix = community ? '/community' : ''
  return (await apiClient.post<{ project_id: number; session_id: string }>(
    `${prefix}/projects/${projectId}/practice-launch`,
  )).data
}

export async function ongoingPractice() {
  return (await apiClient.get<{ project_id: number; template_id: string }[]>('/practice-templates/ongoing')).data
}
