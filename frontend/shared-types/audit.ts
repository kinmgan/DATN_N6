/**
 * Shared types cho UC-04 Audit Log (Admin Portal).
 * Khớp 1-1 với backend DTOs tại:
 *   backend/app/modules/audit/dtos/audit.py
 */

// ---------------------------------------------------------------------------
// Enums / Literals
// ---------------------------------------------------------------------------

export type AuditActorType = 'USER' | 'AGENT'
export type AuditResponseStatus = 'SUCCESS' | 'NOT_FOUND' | 'FAILED' | 'TIMEOUT'

// ---------------------------------------------------------------------------
// Nested refs
// ---------------------------------------------------------------------------

export interface AuditUserRef {
  user_id: string
  username: string
  full_name: string | null
}

export interface AuditWorkspaceRef {
  workspace_id: string
  application_id: string
  company_name: string
  tax_code: string
}

// ---------------------------------------------------------------------------
// List item — KHÔNG có response_result (tránh payload lớn)
// ---------------------------------------------------------------------------

export interface AuditLogItem {
  record_id: string
  queried_at: string            // ISO 8601 datetime string

  // Hệ thống tra cứu
  system_code: string           // e.g. "CIC", "T24"
  system_name: string

  // Chủ thể thực hiện
  actor_type: AuditActorType
  user: AuditUserRef | null     // Có khi actor_type === 'USER'
  run_id: string | null         // Có khi actor_type === 'AGENT'

  // Ngữ cảnh hồ sơ
  workspace: AuditWorkspaceRef

  // Tham số tra cứu
  lookup_key: string
  start_date: string | null     // date ISO string, e.g. "2024-01-01"
  end_date: string | null

  // Kết quả
  response_status: AuditResponseStatus | null
}

// ---------------------------------------------------------------------------
// Detail — MỞ RỘNG từ AuditLogItem, thêm response_result + run_turn
// ---------------------------------------------------------------------------

export interface AuditLogDetail extends AuditLogItem {
  /** Toàn bộ JSON kết quả trả về từ hệ thống ngoài */
  response_result: unknown | null
  /** Câu hỏi chuyên viên khởi tạo InvestigationRun (từ interaction_turns) */
  run_turn: string | null
}

// ---------------------------------------------------------------------------
// Pagination wrapper
// ---------------------------------------------------------------------------

export interface AuditLogListResponse {
  items: AuditLogItem[]
  total: number
  offset: number
  limit: number
}

// ---------------------------------------------------------------------------
// Summary / thống kê
// ---------------------------------------------------------------------------

export interface AuditSummary {
  total: number
  by_system: Record<string, number>  // { "CIC": x, "T24": y }
  by_actor: Record<string, number>   // { "USER": x, "AGENT": y }
  by_status: Record<string, number>  // { "SUCCESS": x, "FAILED": y, ... }
}

// ---------------------------------------------------------------------------
// Feedback Quality Summary (Admin Dashboard)
// ---------------------------------------------------------------------------

export interface FeedbackReasonStat {
  reason: string
  count: number
}

export interface RecentBadFeedbackItem {
  feedback_id: string
  username: string
  user_query: string
  reasons: string[]
  comment: string | null
  created_at: string
}

export interface FeedbackSummary {
  total: number
  good_count: number
  bad_count: number
  good_rate: number
  top_reasons: FeedbackReasonStat[]
  recent_bad: RecentBadFeedbackItem[]
}

// ---------------------------------------------------------------------------
// Filter params — dùng cho cả listLogs, getSummary, exportCsv
// ---------------------------------------------------------------------------

export interface AuditLogFilter {
  since?: string              // ISO 8601 datetime
  until?: string              // ISO 8601 datetime
  system_codes?: string[]     // e.g. ["CIC", "T24"]
  actor_type?: AuditActorType
  user_id?: string
  workspace_id?: string
  workspace_q?: string        // tìm kiếm tên/mã công ty (ILIKE)
  statuses?: AuditResponseStatus[]
  lookup_key?: string         // tìm kiếm lookup_key (ILIKE)
  run_id?: string
  sort?: 'asc' | 'desc'
  offset?: number
  limit?: number
}
