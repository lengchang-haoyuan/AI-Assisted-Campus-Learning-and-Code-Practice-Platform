import type { ReviewIssue } from './submission'
import type { JsonValue } from './project'

export type TeachingClassStatus = 'active' | 'archived'
export type ClassMemberRole = 'teacher' | 'student'
export type ClassMembershipStatus = 'active' | 'left' | 'removed'
export type TeachingAssignmentStatus = 'draft' | 'published' | 'closed' | 'archived'

interface ReviewScope {
  assignment_id: number | null
  version_number: number | null
}

interface ReviewEvolution {
  metric_version: string
  versions: (ReviewScope & {
    versions: number
    submissions: number
    linked_saves: number
    runs: number
    scored: number
    unjudged: number
    compile_error: number
    platform_error: number
    incomparable: number
    incomparable_pairs: number
  })[]
  points: (ReviewScope & {
    knowledge_id: string
    fixed: number
    still_failed: number
    regressed: number
    kept_pass: number
    failed_pairs: number
    incomparable: number
    fix_rate: number | null
  })[]
  transfers: (ReviewScope & {
    knowledge_id: string
    repairs: number
    passed: number
    failed_again: number
    no_followup: number
    observed: number
    observed_students?: number | null
    recurrence_rate: number | null
  })[]
}

export interface ReviewSummary {
  job_id: string
  source_cutoff: string
  assignments: Record<number, string>
  evolution?: ReviewEvolution | null
  knowledge?: Record<string, string>
  metrics: {
    assignment_id: number | null
    version_number: number | null
    issue: ReviewIssue | 'unclassified'
    students: number
    returns: number
    repeated: number
    median_seconds: number | null
    outstanding: number
    pending?: number
    accepted?: number
    same_issue?: number
    other_only?: number
    unknown?: number
    comparable?: number
    repeat_rate?: number | null
    accepted_rate?: number | null
    unmarked_rate?: number | null
  }[]
}

export interface BatchVersion {
  assignment_id: number
  submission_id: number
  version_id: number
  version_number: number
  run_id: number | null
  language: string | null
  decision: 'return' | 'accept' | null
  pair_state: 'matched' | 'gap' | 'different' | 'unavailable' | 'no_next'
}

export interface ReviewDetail {
  student_username: string
  version: BatchVersion
  previous: BatchVersion | null
  following: BatchVersion | null
  test_id: string | null
  knowledge_id: string | null
  outcome: string | null
}

export type DetailKind = 'issues' | 'points' | 'transfers' | 'versions'
export interface ReviewDetailPage {
  job_id: string
  items: ReviewDetail[]
  total: number
  page: number
}

export interface ReviewExample {
  submission_id: number
  assignment_title: string
  version_number: number
  student_username: string
  comment: string
  created_at: string
}

export interface TeachingClassResponse {
  id: number
  name: string
  course_title: string
  term_label: string
  status: TeachingClassStatus
  revision: number
  archived_at: string | null
  created_at: string
  updated_at: string
  viewer_role: 'administrator' | ClassMemberRole
  viewer_member_id: number | null
  viewer_member_revision: number | null
  can_edit: boolean
  can_view_members: boolean
  can_manage_members: boolean
  can_create_assignments: boolean
}

export interface ClassMemberResponse {
  id: number
  campus_membership_id: number
  user_id: number
  username: string
  campus_role: ClassMemberRole | 'administrator'
  member_role: ClassMemberRole
  status: ClassMembershipStatus
  joined_at: string
  left_at: string | null
  revision: number
}

export interface TeachingAssignmentResponse {
  id: number
  class_id: number
  title: string
  instructions: string
  learning_objectives: string[]
  acceptance_criteria: string[]
  due_at: string | null
  status: TeachingAssignmentStatus
  source_project_snapshot: Record<string, JsonValue> | null
  revision: number
  published_at: string | null
  closed_at: string | null
  archived_at: string | null
  created_at: string
  updated_at: string
  can_edit: boolean
  can_publish: boolean
  can_close: boolean
  can_archive: boolean
}

export interface PageResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface TeachingClassCreateInput {
  name: string
  course_title: string
  term_label: string
}

export interface TeachingClassUpdateInput extends Partial<TeachingClassCreateInput> {
  expected_revision: number
  status?: TeachingClassStatus
}

export interface TeachingAssignmentCreateInput {
  practice_template_id?: string | null
  title: string
  instructions: string
  learning_objectives: string[]
  acceptance_criteria: string[]
  due_at: string | null
  source_project_id: number | null
}

export interface TeachingAssignmentUpdateInput extends Partial<TeachingAssignmentCreateInput> {
  expected_revision: number
}
