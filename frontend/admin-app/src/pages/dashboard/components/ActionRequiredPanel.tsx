/**
 * ActionRequiredPanel — Card "Cần xử lý" gọn: 2 dòng cảnh báo xếp dọc.
 *  - Hồ sơ ONBOARDED chờ tạo Workspace
 *  - Hồ sơ IN_PROCESSING có tài liệu lỗi
 */
import type { CreditApplicationListItem } from '@/services/applicationsService'
import { AlertTriangle, CheckCircle, ChevronRight, Loader2, XCircle } from 'lucide-react'
import { Link } from 'react-router'

interface ActionRequiredPanelProps {
  pendingApps: CreditApplicationListItem[]
  pendingTotal: number
  failedWorkspacesCount: number
  loadingPending: boolean
  loadingPipeline: boolean
}

function Row({
  tone,
  loading,
  text,
  to,
  title,
}: {
  tone: 'warn' | 'danger' | 'ok'
  loading: boolean
  text: React.ReactNode
  to?: string
  title: string
}) {
  const toneClass = {
    warn: 'bg-yellow-50 border-yellow-200 text-yellow-800',
    danger: 'bg-red-50 border-red-200 text-red-800',
    ok: 'bg-green-50 border-green-200 text-green-700',
  }[tone]
  const Icon = tone === 'warn' ? AlertTriangle : tone === 'danger' ? XCircle : CheckCircle

  const body = (
    <div className={`flex items-center gap-2.5 px-3 py-2.5 rounded-lg border text-sm ${toneClass}`}>
      {loading ? (
        <Loader2 className="w-4 h-4 animate-spin shrink-0" />
      ) : (
        <Icon className="w-4 h-4 shrink-0" />
      )}
      <div className="min-w-0 flex-1">
        <div className="text-[11px] uppercase tracking-wide opacity-70">{title}</div>
        <div className="font-medium truncate">{loading ? 'Đang kiểm tra...' : text}</div>
      </div>
      {to && !loading && <ChevronRight className="w-4 h-4 shrink-0 opacity-60" />}
    </div>
  )

  return to && !loading ? <Link to={to} className="block hover:opacity-90">{body}</Link> : body
}

export function ActionRequiredPanel({
  pendingApps,
  pendingTotal,
  failedWorkspacesCount,
  loadingPending,
  loadingPipeline,
}: ActionRequiredPanelProps) {
  return (
    <div className="bg-white border border-slate-200/80 shadow-sm rounded-xl p-4 flex flex-col gap-3 h-full min-h-0">
      <h3 className="font-semibold font-heading text-heading text-sm">Cần xử lý</h3>

      <div className="flex-1 min-h-0 overflow-y-auto space-y-2.5">
        <Row
          title="Chờ tạo Workspace"
          tone={pendingTotal > 0 ? 'warn' : 'ok'}
          loading={loadingPending}
          to={pendingTotal > 0 ? '/applications?status=ONBOARDED' : undefined}
          text={
            pendingTotal > 0
              ? `${pendingTotal} hồ sơ đang chờ xử lý`
              : 'Không có hồ sơ chờ xử lý'
          }
        />
        {!loadingPending && pendingApps.slice(0, 2).map((app) => (
          <Link
            key={app.application_id}
            to={`/applications/${app.application_id}`}
            className="flex items-center justify-between text-xs px-2 py-1 rounded hover:bg-slate-50"
          >
            <span className="truncate text-heading font-medium">{app.company_name}</span>
            <span className="text-blue-600 shrink-0 ml-2">Xem</span>
          </Link>
        ))}

        <Row
          title="Pipeline tài liệu"
          tone={failedWorkspacesCount > 0 ? 'danger' : 'ok'}
          loading={loadingPipeline}
          to={failedWorkspacesCount > 0 ? '/applications?status=IN_PROCESSING' : undefined}
          text={
            failedWorkspacesCount > 0
              ? `${failedWorkspacesCount} workspace có tài liệu lỗi`
              : 'Pipeline hoạt động bình thường'
          }
        />
      </div>
    </div>
  )
}
