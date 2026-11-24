/**
 * RecentApplicationsTable — Bảng hồ sơ vay mới nhất (dạng bảng gọn).
 */
import type { ApplicationStatus } from '@shared/index'
import type { CreditApplicationListItem } from '@/services/applicationsService'
import { FileText } from 'lucide-react'
import { Link } from 'react-router'

const STATUS_LABEL: Record<ApplicationStatus, string> = {
  ONBOARDED: 'Chờ xử lý',
  IN_PROCESSING: 'Đang xử lý',
  CLOSED: 'Đã đóng',
}

const STATUS_CLASS: Record<ApplicationStatus, string> = {
  ONBOARDED: 'bg-yellow-50 text-yellow-700 border-yellow-200',
  IN_PROCESSING: 'bg-blue-50 text-blue-700 border-blue-200',
  CLOSED: 'bg-gray-100 text-gray-500 border-gray-200',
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
    <div className="bg-white border border-slate-200/80 shadow-sm rounded-xl p-4 flex flex-col gap-2 h-full min-h-0">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FileText className="w-4 h-4 text-blue-600" />
          <h3 className="font-semibold font-heading text-heading text-sm">Hồ sơ vay mới nhất</h3>
        </div>
        <Link to="/applications" className="text-xs text-blue-600 hover:text-blue-700 hover:underline">Xem tất cả →</Link>
      </div>

      {loading ? (
        <div className="space-y-2 animate-pulse">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="h-8 bg-slate-100 rounded" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <p className="text-sm text-muted text-center py-6">Chưa có hồ sơ nào</p>
      ) : (
        <div className="flex-1 min-h-0 overflow-y-auto">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-slate-50 text-slate-500 text-left">
              <tr>
                <th className="py-1.5 px-2 font-medium rounded-l">Công ty</th>
                <th className="py-1.5 px-2 font-medium">Mã hồ sơ</th>
                <th className="py-1.5 px-2 font-medium">Ngày nhận</th>
                <th className="py-1.5 px-2 font-medium">Trạng thái</th>
                <th className="py-1.5 px-2 font-medium rounded-r" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((app) => (
                <tr key={app.application_id} className="hover:bg-blue-50/40">
                  <td className="py-2 px-2 font-medium text-heading max-w-[220px] truncate" title={app.company_name}>
                    {app.company_name}
                  </td>
                  <td className="py-2 px-2 text-muted font-mono">#{String(app.display_id).slice(0, 8)}</td>
                  <td className="py-2 px-2 text-muted whitespace-nowrap">{formatDate(app.onboard_at)}</td>
                  <td className="py-2 px-2">
                    <span className={`px-2 py-0.5 rounded-full border font-medium whitespace-nowrap ${STATUS_CLASS[app.status]}`}>
                      {STATUS_LABEL[app.status]}
                    </span>
                  </td>
                  <td className="py-2 px-2 text-right">
                    <Link to={`/applications/${app.application_id}`} className="text-blue-600 hover:text-blue-700 hover:underline">Xem</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
