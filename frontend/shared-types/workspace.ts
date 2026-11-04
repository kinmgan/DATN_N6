import type { WorkspaceStatus } from './enums'

export interface WorkspaceOut {
  workspace_id: string
  credit_application_id: string
  title: string
  status: WorkspaceStatus
  created_at: string
}

export interface ThreadOut {
  thread_id: string
  workspace_id: string
  title: string | null
  created_at: string
  updated_at: string
}

export interface WorkspaceBookmarkOut {
  bookmark_id: string
  turn_id: string
  thread_id: string
  thread_title: string | null
  user_query: string
  final_answer: string | null
  note: string | null
  created_at: string
}

