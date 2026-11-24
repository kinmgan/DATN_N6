/**
 * Audit Service — UC-04 Audit Log (Admin Portal).
 *
 * Ánh xạ 1-1 với backend AuditController:
 *   GET /audit/external-queries          → listLogs()
 *   GET /audit/external-queries/summary  → getSummary()
 *   GET /audit/external-queries/export   → exportFile()
 *   GET /audit/external-queries/{id}     → getDetail()
 *
 * Dùng apiClient (axios) từ @/lib/api-client.
 * Error handling: throw AxiosError → caller/React Query tự xử lý.
 */

import { ADMIN_ACCESS_TOKEN_KEY, apiClient } from '@/lib/api-client'
import type {
  AuditLogDetail,
  AuditLogFilter,
  AuditLogListResponse,
  AuditSummary,
  FeedbackSummary,
} from '@shared/index'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/**
 * Chuyển AuditLogFilter sang plain object query params.
 * - Mảng (system_codes, statuses) → "system_codes[]" / "statuses[]"  (FastAPI alias)
 * - Bỏ qua các field undefined / null
 */
function buildParams(filter: AuditLogFilter): Record<string, string | number | string[]> {
  const p: Record<string, string | number | string[]> = {}

  if (filter.since)        p['since']          = filter.since
  if (filter.until)        p['until']          = filter.until
  if (filter.actor_type)   p['actor_type']     = filter.actor_type
  if (filter.user_id)      p['user_id']        = filter.user_id
  if (filter.workspace_id) p['workspace_id']   = filter.workspace_id
  if (filter.workspace_q)  p['workspace_q']    = filter.workspace_q
  if (filter.lookup_key)   p['lookup_key']     = filter.lookup_key
  if (filter.run_id)       p['run_id']         = filter.run_id
  if (filter.sort)         p['sort']           = filter.sort
  if (filter.offset !== undefined) p['offset'] = filter.offset
  if (filter.limit  !== undefined) p['limit']  = filter.limit

  // Mảng: FastAPI nhận alias "system_codes[]" và "statuses[]"
  if (filter.system_codes?.length) p['system_codes[]'] = filter.system_codes
  if (filter.statuses?.length)     p['statuses[]']     = filter.statuses

  return p
}

// ---------------------------------------------------------------------------
// Service
// ---------------------------------------------------------------------------

export const auditService = {
  /**
   * Lấy danh sách nhật ký kiểm toán (có phân trang + filter).
   * Endpoint: GET /audit/external-queries
   */
  async listLogs(filter: AuditLogFilter = {}): Promise<AuditLogListResponse> {
    const { data } = await apiClient.get<AuditLogListResponse>(
      '/audit/external-queries',
      { params: buildParams(filter) },
    )
    return data
  },

  /**
   * Thống kê tổng hợp theo cùng filter: by_system, by_actor, by_status.
   * Endpoint: GET /audit/external-queries/summary
   */
  async getSummary(filter: AuditLogFilter = {}): Promise<AuditSummary> {
    const { data } = await apiClient.get<AuditSummary>(
      '/audit/external-queries/summary',
      { params: buildParams(filter) },
    )
    return data
  },

  /**
   * Chi tiết 1 bản ghi — có response_result + run_turn.
   * Endpoint: GET /audit/external-queries/{record_id}
   */
  async getDetail(recordId: string): Promise<AuditLogDetail> {
    const { data } = await apiClient.get<AuditLogDetail>(
      `/audit/external-queries/${recordId}`,
    )
    return data
  },

  /**
   * Xuất nhật ký ra Excel (.xlsx) hoặc CSV.
   * Endpoint: GET /audit/external-queries/export
   *
   * Trả về Blob — caller tự trigger download, ví dụ:
   *   const url = URL.createObjectURL(blob)
   *   const a = document.createElement('a'); a.href = url; a.click()
   */
  async exportFile(filter: AuditLogFilter = {}, format: 'xlsx' | 'csv' = 'xlsx'): Promise<Blob> {
    const token = localStorage.getItem(ADMIN_ACCESS_TOKEN_KEY)
    const params = new URLSearchParams()
    params.append('format', format)

    // Build URLSearchParams thủ công vì axios không serialize mảng đúng alias
    const p = buildParams(filter)
    for (const [key, val] of Object.entries(p)) {
      if (Array.isArray(val)) {
        val.forEach((v) => params.append(key, v))
      } else {
        params.append(key, String(val))
      }
    }

    const response = await fetch(
      `/api/v1/audit/external-queries/export?${params.toString()}`,
      {
        method: 'GET',
        headers: {
          Accept:
            format === 'xlsx'
              ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
              : 'text/csv',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
      },
    )

    if (!response.ok) {
      throw new Error(`Export thất bại: HTTP ${response.status}`)
    }

    return response.blob()
  },

  /**
   * Thống kê chất lượng phản hồi AI từ đánh giá của chuyên viên (Admin Dashboard).
   * Endpoint: GET /audit/feedback-summary
   */
  async getFeedbackSummary(): Promise<FeedbackSummary> {
    const { data } = await apiClient.get<FeedbackSummary>('/audit/feedback-summary')
    return data
  },
}
