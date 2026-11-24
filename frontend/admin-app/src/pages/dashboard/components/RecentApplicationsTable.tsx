/**
 * RecentApplicationsTable — Zone C (cột trái): Top 5 hồ sơ vay mới nhất.
 */
import type { ApplicationStatus } from '@shared/index'
import type { CreditApplicationListItem } from '@/services/applicationsService'
import { FileText, Loader2 } from 'lucide-react'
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
    <div className="bg-surface border border-line rounded-xl p-5 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FileText className="w-4 h-4 text-brand" />
          <h3 className="font-semibold font-heading text-heading text-sm">Hồ sơ vay mới nhất</h3>
        </div>
        <Link to="/applications" className="text-xs text-brand hover:underline">Xem tất cả →</Link>
      </div>

      {loading ? (
        <div className="space-y-2 animate-pulse">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="h-10 bg-line rounded" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <p className="text-sm text-muted text-center py-6">Chưa có hồ sơ nào</p>
      ) : (
        <ul className="divide-y divide-line">
          {items.map((app) => (
            <li key={app.application_id} className="flex items-center justify-between py-2 gap-2">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5">
                  <span className="font-medium text-sm text-heading truncate">{app.company_name}</span>
                  <span className="text-xs text-muted shrink-0">#{app.display_id}</span>
                </div>
                <div className="text-xs text-muted mt-0.5">{formatDate(app.onboard_at)}</div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className={`text-xs px-2 py-0.5 rounded-full border font-medium ${STATUS_CLASS[app.status]}`}>
                  {STATUS_LABEL[app.status]}
                </span>
                <Link
                  to={`/applications/${app.application_id}`}
                  className="text-xs text-brand hover:underline"
                >
                  Xem
                </Link>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
