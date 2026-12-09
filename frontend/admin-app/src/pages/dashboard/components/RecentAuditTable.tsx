/**
 * RecentAuditTable — Audit log gần nhất (danh sách gọn, cuộn nội bộ).
 */
import type { AuditLogListResponse } from '@shared/index'
import { Link } from 'react-router'

interface RecentAuditTableProps {
  data: AuditLogListResponse | null
  loading: boolean
}

function formatTime(iso: string) {
  try {
    return new Date(iso).toLocaleString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

export function RecentAuditTable({ data, loading }: RecentAuditTableProps) {
  const items = data?.items ?? []

  return (
    <div className="editorial-panel flex flex-col gap-3 h-full">
      <div className="flex items-center justify-between px-1 pt-1">
        <h3 className="font-semibold font-heading text-heading text-[15px]">Tra cứu gần nhất</h3>
        <Link
          to="/audit"
          className="px-3.5 py-1 rounded-full text-xs font-semibold bg-[#f2a93b] text-[#1a2e38] hover:bg-[#e59a28] transition-colors"
        >
          Xem tất cả
        </Link>
      </div>

      {loading ? (
        <div className="space-y-2 animate-pulse">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="h-8 bg-platinum rounded" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <p className="text-sm text-muted text-center py-6">Chưa có nhật ký nào</p>
      ) : (
        <ul className="flex-1 divide-y divide-line">
          {items.map((log) => {
            const caller = log.actor_type === 'AGENT' ? 'Trợ lý AI' : (log.user?.username ?? '—')
            const statusOk = log.response_status === 'SUCCESS'
            const statusLabel =
              log.response_status === 'SUCCESS'
                ? 'Thành công'
                : log.response_status === 'FAILED'
                  ? 'Lỗi'
                  : log.response_status === 'NOT_FOUND'
                    ? 'Không tìm thấy'
                    : log.response_status === 'TIMEOUT'
                      ? 'Quá thời gian'
                      : 'Chưa rõ'
            return (
              <li key={log.record_id} className="flex items-center justify-between py-1.5 gap-2">
                <div className="min-w-0 flex-1">
                  <div className="text-xs font-medium text-heading truncate">
                    {log.system_name ?? log.system_code}
                  </div>
                  <div className="text-[11px] text-muted truncate">
                    {caller} · {formatTime(log.queried_at)}
                  </div>
                </div>
                <span
                  className={`text-[10px] px-1.5 py-0.5 rounded-full border font-medium shrink-0 ${
                    statusOk
                      ? 'bg-lime/40 text-brand border-lime'
                      : 'bg-red-50 text-red-700 border-red-200'
                  }`}
                >
                  {statusLabel}
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
