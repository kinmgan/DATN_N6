/**
 * AuditLogTable — Bảng hiển thị danh sách nhật ký kiểm toán.
 *
 * Columns: STT · Thời gian · Hệ thống · Chủ thể · Hồ sơ · Mã tra cứu · Trạng thái
 *
 * States:
 *  - loading  → skeleton rows
 *  - empty    → "Không có bản ghi phù hợp" + nút xóa lọc
 *  - error    → ErrorAlert + retry button
 *  - normal   → rows, click → mở drawer
 *
 * Tái dùng Pagination từ components/users/Pagination.tsx
 */

import { RefreshCw } from 'lucide-react'
import type { AuditLogFilter, AuditLogItem, AuditLogListResponse } from '@shared/index'
import { Pagination } from '@/components/users/Pagination'
import { ActorBadge, StatusBadge, SystemBadge } from './AuditStatusBadge'

// ─── Skeleton ─────────────────────────────────────────────────────────────────

function SkeletonRow() {
  return (
    <tr className="animate-pulse">
      {Array.from({ length: 7 }).map((_, i) => (
        <td key={i} className="py-3.5 px-4 border-r border-line last:border-r-0">
          <div className="h-4 bg-surface rounded w-3/4 mx-auto" />
        </td>
      ))}
    </tr>
  )
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function formatDatetime(iso: string): string {
  try {
    return new Intl.DateTimeFormat('vi-VN', {
      day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit', second: '2-digit',
      hour12: false,
    }).format(new Date(iso))
  } catch {
    return iso
  }
}

// ─── Main ─────────────────────────────────────────────────────────────────────

interface Props {
  data: AuditLogListResponse | null
  loading: boolean
  error: string | null
  filter: AuditLogFilter
  onRetry: () => void
  onClearFilter: () => void
  onRowClick: (item: AuditLogItem) => void
  onPageChange: (offset: number) => void
}

export function AuditLogTable({
  data,
  loading,
  error,
  filter,
  onRetry,
  onClearFilter,
  onRowClick,
  onPageChange,
}: Props) {
  const offset = filter.offset ?? 0
  const limit  = filter.limit  ?? 50

  return (
    <div className="space-y-3">
      <div className="overflow-x-auto rounded-xl border border-line bg-page shadow-2xs">
        <table className="w-full text-left text-sm border-collapse">
          {/* Header */}
          <thead className="bg-surface text-heading font-semibold border-b border-line">
            <tr>
              <th className="py-3.5 px-4 text-center w-14 border-r border-line">STT</th>
              <th className="py-3.5 px-4 w-44 border-r border-line">Thời gian</th>
              <th className="py-3.5 px-4 w-24 text-center border-r border-line">Hệ thống</th>
              <th className="py-3.5 px-4 border-r border-line">Chủ thể</th>
              <th className="py-3.5 px-4 border-r border-line">Hồ sơ</th>
              <th className="py-3.5 px-4 border-r border-line">Mã tra cứu</th>
              <th className="py-3.5 px-4 w-36 text-center">Trạng thái</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-line">
            {/* Loading */}
            {loading && Array.from({ length: 8 }).map((_, i) => <SkeletonRow key={i} />)}

            {/* Error */}
            {!loading && error && (
              <tr>
                <td colSpan={7} className="py-10 text-center">
                  <div className="text-red-600 text-sm mb-3">{error}</div>
                  <button
                    type="button"
                    onClick={onRetry}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border border-line bg-page text-heading hover:bg-surface transition cursor-pointer"
                  >
                    <RefreshCw className="w-4 h-4" />
                    Thử lại
                  </button>
                </td>
              </tr>
            )}

            {/* Empty */}
            {!loading && !error && data?.items.length === 0 && (
              <tr>
                <td colSpan={7} className="py-12 text-center">
                  <div className="text-muted text-sm mb-3">Không có bản ghi phù hợp</div>
                  <button
                    type="button"
                    onClick={onClearFilter}
                    className="text-xs text-brand hover:underline cursor-pointer"
                  >
                    Xóa bộ lọc
                  </button>
                </td>
              </tr>
            )}

            {/* Data rows */}
            {!loading && !error && data?.items.map((item, idx) => (
              <tr
                key={item.record_id}
                onClick={() => onRowClick(item)}
                className="hover:bg-surface cursor-pointer transition-colors group"
                title="Nhấn để xem chi tiết"
              >
                {/* STT */}
                <td className="py-3.5 px-4 text-center font-medium text-muted border-r border-line">
                  {offset + idx + 1}
                </td>

                {/* Thời gian */}
                <td className="py-3.5 px-4 border-r border-line">
                  <span className="font-mono text-xs text-heading">
                    {formatDatetime(item.queried_at)}
                  </span>
                </td>

                {/* Hệ thống */}
                <td className="py-3.5 px-4 text-center border-r border-line">
                  <SystemBadge systemCode={item.system_code} />
                </td>

                {/* Chủ thể */}
                <td className="py-3.5 px-4 border-r border-line">
                  <ActorBadge
                    actorType={item.actor_type}
                    user={item.user}
                    runId={item.run_id}
                  />
                </td>

                {/* Hồ sơ */}
                <td className="py-3.5 px-4 border-r border-line">
                  <div className="font-medium text-heading text-xs group-hover:text-brand transition truncate max-w-40">
                    {item.workspace.company_name}
                  </div>
                  <div className="text-[11px] text-muted font-mono mt-0.5">
                    MST: {item.workspace.tax_code}
                  </div>
                </td>

                {/* Mã tra cứu */}
                <td className="py-3.5 px-4 border-r border-line">
                  <span className="font-mono text-xs text-heading">{item.lookup_key}</span>
                  {(item.start_date || item.end_date) && (
                    <div className="text-[11px] text-muted mt-0.5">
                      {item.start_date ?? '?'} → {item.end_date ?? '?'}
                    </div>
                  )}
                </td>

                {/* Trạng thái */}
                <td className="py-3.5 px-4 text-center">
                  <StatusBadge status={item.response_status as Parameters<typeof StatusBadge>[0]['status']} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {data && data.total > limit && (
        <Pagination
          total={data.total}
          offset={offset}
          limit={limit}
          onPageChange={onPageChange}
        />
      )}
    </div>
  )
}
