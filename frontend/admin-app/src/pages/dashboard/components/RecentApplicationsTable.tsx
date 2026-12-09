/**
 * RecentApplicationsTable — Bảng hồ sơ vay mới nhất (dạng bảng gọn).
 */
import type { ApplicationStatus } from '@shared/index'
import type { CreditApplicationListItem } from '@/services/applicationsService'
import { Link } from 'react-router'
import { Badge } from '@/components/ui/primitives'

const STATUS_BADGE: Record<ApplicationStatus, { label: string; variant: 'amber' | 'emerald' | 'zinc' }> = {
  ONBOARDED: { label: 'Chờ tiếp nhận', variant: 'amber' },
  IN_PROCESSING: { label: 'Đang thẩm định', variant: 'emerald' },
  CLOSED: { label: 'Đã đóng', variant: 'zinc' },
}

interface RecentApplicationsTableProps {
  items: CreditApplicationListItem[]
  loading: boolean
}

function formatDate(iso: string) {
  try {
    return new Date(iso).toLocaleDateString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    })
  } catch {
    return iso
  }
}

export function RecentApplicationsTable({ items, loading }: RecentApplicationsTableProps) {
  return (
    <div className="editorial-panel flex flex-col gap-3 h-full">
      <div className="flex items-center justify-between px-1 pt-1">
        <h3 className="font-semibold font-heading text-heading text-[15px]">Hồ sơ vay mới nhất</h3>
        <Link
          to="/applications"
          className="px-3.5 py-1 rounded-full text-xs font-semibold bg-[#f2a93b] text-[#1a2e38] hover:bg-[#e59a28] transition-colors"
        >
          Xem tất cả
        </Link>
      </div>

      {loading ? (
        <div className="space-y-2 animate-pulse">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="h-9 bg-surface rounded-xl" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <p className="text-sm text-muted text-center py-6">Chưa có hồ sơ nào</p>
      ) : (
        <div className="flex-1 overflow-x-auto">
          <table className="editorial-table text-left">
            <thead>
              <tr>
                <th>Doanh nghiệp</th>
                <th>Mã hồ sơ</th>
                <th>Ngày nhận</th>
                <th>Trạng thái</th>
              </tr>
            </thead>
            <tbody>
              {items.map((app) => {
                const st = STATUS_BADGE[app.status]
                return (
                  <tr key={app.application_id}>
                    <td className="max-w-[230px] truncate font-medium text-heading" title={app.company_name}>
                      <Link to={`/applications/${app.application_id}`} className="hover:text-brand transition-colors">
                        {app.company_name}
                      </Link>
                    </td>
                    <td className="text-xs text-muted font-mono">#{String(app.display_id).slice(0, 8)}</td>
                    <td className="text-xs text-muted whitespace-nowrap tabular-nums">{formatDate(app.onboard_at)}</td>
                    <td>
                      <Badge variant={st.variant}>{st.label}</Badge>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
