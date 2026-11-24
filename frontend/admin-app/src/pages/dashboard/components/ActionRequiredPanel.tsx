/**
 * ActionRequiredPanel — Zone B: Panel cảnh báo & hành động cần xử lý ngay.
 * B1: Hồ sơ ONBOARDED chờ tạo Workspace
 * B2: Hồ sơ IN_PROCESSING có tài liệu lỗi
 */
import type { CreditApplicationListItem } from '@/services/applicationsService'
import { AlertTriangle, CheckCircle, Clock, Loader2, XCircle } from 'lucide-react'
import { Link } from 'react-router'

interface ActionRequiredPanelProps {
  pendingApps: CreditApplicationListItem[]
  pendingTotal: number
  failedWorkspacesCount: number
  loadingPending: boolean
  loadingPipeline: boolean
}

export function ActionRequiredPanel({
  pendingApps,
  pendingTotal,
  failedWorkspacesCount,
  loadingPending,
  loadingPipeline,
}: ActionRequiredPanelProps) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {/* B1 — Hồ sơ chờ xử lý */}
      <div className="bg-surface border border-line rounded-xl p-5 space-y-3">
        <div className="flex items-center gap-2">
          <Clock className="w-4 h-4 text-yellow-600" />
          <h3 className="font-semibold font-heading text-heading text-sm">Hồ sơ chờ tạo Workspace</h3>
        </div>

        {loadingPending ? (
          <div className="flex items-center gap-2 text-sm text-muted animate-pulse">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Đang tải...</span>
          </div>
        ) : pendingTotal > 0 ? (
          <div className="space-y-2">
            <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-yellow-50 border border-yellow-200 text-yellow-800 text-sm font-medium">
              <AlertTriangle className="w-4 h-4 text-yellow-600 shrink-0" />
              <span>Có <strong>{pendingTotal}</strong> hồ sơ đang chờ xử lý</span>
            </div>
            <ul className="space-y-1">
              {pendingApps.slice(0, 3).map((app) => (
                <li key={app.application_id} className="flex items-center justify-between text-xs py-1 px-2 rounded hover:bg-page transition-colors">
                  <div>
                    <span className="font-medium text-heading">{app.company_name}</span>
                    <span className="text-muted ml-1">#{app.display_id}</span>
                  </div>
                  <Link
                    to={`/applications/${app.application_id}`}
                    className="text-brand hover:underline shrink-0 ml-2"
                  >
                    Xem
                  </Link>
                </li>
              ))}
            </ul>
            <Link
              to="/applications?status=ONBOARDED"
              className="inline-flex items-center gap-1 text-xs font-medium text-brand hover:underline"
            >
              → Xem tất cả {pendingTotal} hồ sơ
            </Link>
          </div>
        ) : (
          <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-green-50 border border-green-200 text-green-700 text-sm">
            <CheckCircle className="w-4 h-4 shrink-0" />
            <span>Không có hồ sơ chờ xử lý</span>
          </div>
        )}
      </div>

      {/* B2 — Trạng thái pipeline xử lý tài liệu */}
      <div className="bg-surface border border-line rounded-xl p-5 space-y-3">
        <div className="flex items-center gap-2">
          <XCircle className="w-4 h-4 text-red-500" />
          <h3 className="font-semibold font-heading text-heading text-sm">Pipeline xử lý tài liệu</h3>
        </div>

        {loadingPipeline ? (
          <div className="flex items-center gap-2 text-sm text-muted animate-pulse">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Đang kiểm tra...</span>
          </div>
        ) : failedWorkspacesCount > 0 ? (
          <div className="space-y-2">
            <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm font-medium">
              <XCircle className="w-4 h-4 text-red-600 shrink-0" />
              <span><strong>{failedWorkspacesCount}</strong> workspace có tài liệu lỗi xử lý</span>
            </div>
            <Link
              to="/applications?status=IN_PROCESSING"
              className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:underline"
            >
              → Kiểm tra ngay
            </Link>
          </div>
        ) : (
          <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-blue-50 border border-blue-200 text-blue-700 text-sm">
            <CheckCircle className="w-4 h-4 shrink-0" />
            <span>Pipeline đang hoạt động bình thường</span>
          </div>
        )}
      </div>
    </div>
  )
}
