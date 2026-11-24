/**
 * SystemHealthPanel — Zone D: Sức khỏe hệ thống.
 * D1: Document Processing Overview (progress bar cho IN_PROCESSING workspaces)
 * D2: Knowledge Base Health
 */
import type { CreditApplicationListItem } from '@/services/applicationsService'
import type { KnowledgeDocumentListResponse } from '@/services/knowledgeService'
import { Database, FileStack, Loader2 } from 'lucide-react'

interface SystemHealthPanelProps {
  processingApps: CreditApplicationListItem[]
  loadingProcessing: boolean
  kbData: KnowledgeDocumentListResponse | null
  loadingKb: boolean
}

function ProgressBar({ value, max, colorClass }: { value: number; max: number; colorClass: string }) {
  const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-2 bg-line rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all ${colorClass}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs text-muted w-16 text-right">
        {value}/{max} ({pct}%)
      </span>
    </div>
  )
}

export function SystemHealthPanel({
  processingApps,
  loadingProcessing,
  kbData,
  loadingKb,
}: SystemHealthPanelProps) {
  // Tổng hợp document stats từ IN_PROCESSING workspaces
  const totalDocs = processingApps.reduce((s, a) => s + (a.total_documents ?? 0), 0)
  const indexedDocs = processingApps.reduce((s, a) => s + (a.indexed_documents ?? 0), 0)
  const failedDocs = processingApps.reduce((s, a) => s + (a.failed_documents ?? 0), 0)
  const pendingDocs = processingApps.reduce((s, a) => s + (a.pending_documents ?? 0), 0)

  // KB stats
  const kbTotal = kbData?.total ?? 0
  const kbItems = kbData?.items ?? []
  const latestDoc = kbItems[0]?.latest_version
  const latestUpdated = latestDoc?.updated_at
    ? new Date(latestDoc.updated_at).toLocaleDateString('vi-VN')
    : '—'

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {/* D1 — Document Pipeline Overview */}
      <div className="bg-surface border border-line rounded-xl p-5 space-y-4">
        <div className="flex items-center gap-2">
          <FileStack className="w-4 h-4 text-blue-600" />
          <h3 className="font-semibold font-heading text-heading text-sm">Document Processing</h3>
          <span className="ml-auto text-xs text-muted">{processingApps.length} workspace đang xử lý</span>
        </div>

        {loadingProcessing ? (
          <div className="space-y-3 animate-pulse">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-6 bg-line rounded" />
            ))}
          </div>
        ) : processingApps.length === 0 ? (
          <p className="text-sm text-muted">Không có workspace nào đang xử lý</p>
        ) : (
          <div className="space-y-3">
            <div>
              <div className="flex justify-between text-xs text-muted mb-1">
                <span>Đã indexed</span>
              </div>
              <ProgressBar value={indexedDocs} max={totalDocs} colorClass="bg-green-500" />
            </div>
            <div>
              <div className="flex justify-between text-xs text-muted mb-1">
                <span>Đang xử lý</span>
              </div>
              <ProgressBar value={pendingDocs} max={totalDocs} colorClass="bg-blue-500" />
            </div>
            {failedDocs > 0 && (
              <div>
                <div className="flex justify-between text-xs text-red-600 mb-1 font-medium">
                  <span>⚠ Lỗi xử lý</span>
                </div>
                <ProgressBar value={failedDocs} max={totalDocs} colorClass="bg-red-500" />
              </div>
            )}

            {failedDocs === 0 && (
              <p className="text-xs text-green-600 font-medium">✓ Không có tài liệu lỗi</p>
            )}
          </div>
        )}
      </div>

      {/* D2 — Knowledge Base Health */}
      <div className="bg-surface border border-line rounded-xl p-5 space-y-4">
        <div className="flex items-center gap-2">
          <Database className="w-4 h-4 text-purple-600" />
          <h3 className="font-semibold font-heading text-heading text-sm">Knowledge Base</h3>
        </div>

        {loadingKb ? (
          <div className="space-y-2 animate-pulse">
            <div className="h-6 bg-line rounded" />
            <div className="h-4 w-40 bg-line rounded" />
          </div>
        ) : (
          <div className="space-y-3">
            <div className="flex items-center justify-between py-2 border-b border-line">
              <span className="text-sm text-muted">Tổng văn bản pháp lý</span>
              <span className="font-bold text-heading text-xl">{kbTotal.toLocaleString()}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted">Cập nhật gần nhất</span>
              <span className="text-sm text-heading font-medium">{latestUpdated}</span>
            </div>
            {latestDoc?.title && (
              <div className="text-xs text-muted truncate">
                📄 {latestDoc.title}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
