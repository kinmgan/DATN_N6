/**
 * RecentAuditTable — Zone C (cột phải): Top 5 audit log gần nhất.
 */
import type { AuditLogListResponse } from '@shared/index'
import { Activity } from 'lucide-react'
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
    <div className="bg-surface border border-line rounded-xl p-5 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Activity className="w-4 h-4 text-orange-500" />
          <h3 className="font-semibold font-heading text-heading text-sm">Audit Log gần nhất</h3>
        </div>
        <Link to="/audit" className="text-xs text-brand hover:underline">Xem tất cả →</Link>
      </div>

      {loading ? (
        <div className="space-y-2 animate-pulse">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="h-10 bg-line rounded" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <p className="text-sm text-muted text-center py-6">Chưa có nhật ký nào</p>
      ) : (
        <ul className="divide-y divide-line">
          {items.map((log) => {
            const caller =
              log.actor_type === 'AGENT'
                ? 'AI Agent'
                : (log.user?.username ?? '—')
            const statusOk = log.response_status === 'SUCCESS'
            return (
              <li key={log.record_id} className="flex items-center justify-between py-2 gap-2">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5">
                    <span className="font-medium text-sm text-heading">
                      {log.system_name ?? log.system_code}
                    </span>
                    <span className="text-xs text-muted truncate">{caller}</span>
                  </div>
                  <div className="text-xs text-muted mt-0.5">{formatTime(log.queried_at)}</div>
                </div>
                <span
                  className={`text-xs px-2 py-0.5 rounded-full border font-medium shrink-0 ${
                    statusOk
                      ? 'bg-green-50 text-green-700 border-green-200'
                      : 'bg-red-50 text-red-700 border-red-200'
                  }`}
                >
                  {log.response_status ?? 'UNKNOWN'}
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
