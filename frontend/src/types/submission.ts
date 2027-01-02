import type { PageResponse } from './teaching'
import type { PracticeLanguage } from './practice'

export type SubmissionStatus = 'submitted' | 'returned' | 'accepted'
export const issueLabels = { logic: '代码逻辑', cleaning: '数据清洗', visualization: '可视化', other: '其他' } as const
export type ReviewIssue = keyof typeof issueLabels
export type FeedbackDecision = 'accept' | 'return'
export type NotificationKind =
  | 'assignment_published'
  | 'feedback_created'
  | 'community_publication_changed'
  | 'community_case_resolved'

export interface FeedbackResponse {
  id: number
  decision: FeedbackDecision
  issues: ReviewIssue[]
  comment: string
  created_at: string
}

export interface JudgeSummary {
  run_id: number
  completed_at: string | null
  test_set_version: string
  public_results: Record<string, string>
  status: 'pending' | 'running' | 'completed' | 'failed'
  exit_type: 'passed' | 'wrong_answer' | 'runtime_error' | 'compile_error' | 'timeout' | 'resource_limit' | 'platform_error' | null
  queue_ms: number | null
  compile_ms: number | null
  elapsed_ms: number | null
  passed: number | null
  total: number | null
  diagnostic: string | null
  public_failures: { test_id: string; result: NonNullable<JudgeSummary['exit_type']>; expected: string; actual: string | null }[]
}

export interface SubmissionVersionResponse {
  judge: JudgeSummary | null
  practice_snapshot: {
    language: PracticeLanguage | null
    attempt_no: number | null
    template_id: string
    template_version: string
    task: string
    signature: string
    code: string
  } | null
  id: number
  version_number: number
  summary: string
  repository_url: string | null
  repository_ref: string | null
  source_project_title: string | null
  has_project_reference: boolean
  status: SubmissionStatus
  submitted_at: string
  reviewed_at: string | null
  revision: number
  feedback: FeedbackResponse | null
}

export interface SubmissionResponse {
  id: number
  class_id: number
  assignment_id: number
  assignment_title: string
  assignment_due_at: string
  student_username: string
  latest_version_number: number
  revision: number
  created_at: string
  updated_at: string
  latest_version: SubmissionVersionResponse
  can_review: boolean
  can_submit_next: boolean
  is_owner: boolean
}

export interface SubmissionCreateInput {
  practice_attempt_id?: string
  request_key: string
  expected_latest_version: number
  summary: string
  repository_url: string | null
  repository_ref: string | null
  source_project_id: number | null
}

export interface NotificationResponse {
  id: number
  kind: NotificationKind
  assignment_id: number | null
  feedback_id: number | null
  submission_id: number | null
  community_publication_id: number | null
  community_case_id: number | null
  created_at: string
  read_at: string | null
}

export interface PendingAssignmentResponse {
  id: number
  class_id: number
  title: string
  due_at: string
  submission_id: number | null
  current_status: SubmissionStatus | null
}

export interface NotificationPageResponse extends PageResponse<NotificationResponse> {
  unread_count: number
}

export type SubmissionPageResponse = PageResponse<SubmissionResponse>
export type SubmissionVersionPageResponse = PageResponse<SubmissionVersionResponse>
export type PendingAssignmentPageResponse = PageResponse<PendingAssignmentResponse>
