/**
 * SystemHealthPanel — Sức khỏe hệ thống (1 card gọn):
 *  - Document Processing (progress bar)
 *  - Knowledge Base (tổng văn bản + cập nhật gần nhất)
 */
import type { CreditApplicationListItem } from '@/services/applicationsService'
import type { KnowledgeDocumentListResponse } from '@/services/knowledgeService'
import { Database, FileStack } from 'lucide-react'

interface SystemHealthPanelProps {
  processingApps: CreditApplicationListItem[]
  loadingProcessing: boolean
  kbData: KnowledgeDocumentListResponse | null
  loadingKb: boolean
}

function Bar({
  label,
  value,
  max,
  colorClass,
  labelClass = 'text-muted',
}: {
  label: string
  value: number
  max: number
  colorClass: string
  labelClass?: string
}) {
  const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0
  return (
    <div>
      <div className={`flex justify-between text-[11px] mb-0.5 ${labelClass}`}>
        <span>{label}</span>
        <span>{value}/{max} ({pct}%)</span>
      </div>
      <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
        <div className={`h-full rounded-full transition-all ${colorClass}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

export function SystemHealthPanel({
  processingApps,
  loadingProcessing,
  kbData,
  loadingKb,
}: SystemHealthPanelProps) {
  const totalDocs = processingApps.reduce((s, a) => s + (a.total_documents ?? 0), 0)
  const indexedDocs = processingApps.reduce((s, a) => s + (a.indexed_documents ?? 0), 0)
  const failedDocs = processingApps.reduce((s, a) => s + (a.failed_documents ?? 0), 0)
  const pendingDocs = processingApps.reduce((s, a) => s + (a.pending_documents ?? 0), 0)

  const kbTotal = kbData?.total ?? 0
  const latestDoc = kbData?.items?.[0]?.latest_version
  const latestUpdated = latestDoc?.updated_at
    ? new Date(latestDoc.updated_at).toLocaleDateString('vi-VN')
    : '—'

  return (
    <div className="bg-white border border-slate-200/80 shadow-sm rounded-xl p-4 flex flex-col gap-3 h-full min-h-0">
      <h3 className="font-semibold font-heading text-heading text-sm">Sức khỏe hệ thống</h3>

      <div className="flex-1 min-h-0 overflow-y-auto space-y-4">
        {/* Document Processing */}
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-xs text-heading font-medium">
            <FileStack className="w-3.5 h-3.5 text-blue-600" />
            Document Processing
            <span className="ml-auto text-muted font-normal">{processingApps.length} workspace</span>
          </div>
          {loadingProcessing ? (
            <div className="space-y-2 animate-pulse">
              <div className="h-5 bg-slate-100 rounded" />
              <div className="h-5 bg-slate-100 rounded" />
            </div>
          ) : processingApps.length === 0 ? (
            <p className="text-xs text-muted">Không có workspace nào đang xử lý</p>
          ) : (
            <div className="space-y-2">
              <Bar label="Đã indexed" value={indexedDocs} max={totalDocs} colorClass="bg-green-500" />
              <Bar label="Đang xử lý" value={pendingDocs} max={totalDocs} colorClass="bg-blue-500" />
              <Bar
                label={failedDocs > 0 ? '⚠ Lỗi xử lý' : 'Lỗi xử lý'}
                value={failedDocs}
                max={totalDocs}
                colorClass="bg-red-500"
                labelClass={failedDocs > 0 ? 'text-red-600 font-medium' : 'text-muted'}
              />
            </div>
          )}
        </div>

        {/* Knowledge Base */}
        <div className="pt-3 border-t border-slate-100 space-y-1.5">
          <div className="flex items-center gap-2 text-xs text-heading font-medium">
            <Database className="w-3.5 h-3.5 text-purple-600" />
            Knowledge Base
          </div>
          {loadingKb ? (
            <div className="h-10 bg-slate-100 rounded animate-pulse" />
          ) : (
            <>
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted">Tổng văn bản pháp lý</span>
                <span className="font-bold text-heading text-base">{kbTotal.toLocaleString()}</span>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted">Cập nhật gần nhất</span>
                <span className="text-heading font-medium">{latestUpdated}</span>
              </div>
              {latestDoc?.title && (
                <div className="text-[11px] text-muted truncate" title={latestDoc.title}>
                  {latestDoc.title}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
