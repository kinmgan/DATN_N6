import { AlertCircle, Loader2, RefreshCw, X } from 'lucide-react'
import { useRef } from 'react'
import { SelectionAskButton } from '@/components/overview/SelectionAskButton'
import { OverviewSectionCard } from '@/components/overview/OverviewSectionCard'
import { getSectionViewState, isAwaitingNewResult } from '@/components/overview/overviewUtils'
import { type TextSelectionInfo, useTextSelection } from '@/hooks/useTextSelection'
import { useOverview } from '@/hooks/useOverview'
import { getErrorMessage } from '@/lib/api-client'

export interface OverviewSidePanelProps {
  workspaceId: string
  onClose: () => void
  /** Chuyên viên bôi đen một đoạn và bấm "Hỏi về đoạn này": đưa đoạn trích vào ô chat đang mở */
  onAskAboutSelection: (selection: { text: string; source: string }) => void
}

/** Khung Tổng quan nửa màn hình bên phải của màn hội thoại (cùng kiểu với khung "Tra cứu nguồn") */
export function OverviewSidePanel({
  workspaceId,
  onClose,
  onAskAboutSelection,
}: OverviewSidePanelProps) {
  const contentRef = useRef<HTMLDivElement | null>(null)
  const { selection, clear } = useTextSelection(contentRef)
  const {
    overview,
    sections,
    pending,
    isLoading,
    isError,
    error,
    refetch,
    anyBusy,
    actionError,
    refreshSection,
    refreshAll,
  } = useOverview(workspaceId)

  const handleAsk = (sel: TextSelectionInfo) => {
    onAskAboutSelection({ text: sel.text, source: sel.source })
    clear()
  }

  let body: React.ReactNode = null
  if (isLoading) {
    body = (
      <div className="py-16 flex flex-col items-center gap-3 text-sm text-muted">
        <Loader2 className="w-5 h-5 animate-spin text-accent" />
        <span>Đang tải tổng quan hồ sơ...</span>
      </div>
    )
  } else if (isError && !overview) {
    body = (
      <div
        role="alert"
        className="rounded-2xl border border-red-200 bg-red-50/90 p-4 text-sm text-red-700 space-y-3"
      >
        <div className="flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{getErrorMessage(error, 'Không thể tải tổng quan hồ sơ.')}</span>
        </div>
        <button
          type="button"
          onClick={refetch}
          className="px-3 py-1.5 rounded-lg text-xs font-medium bg-white border border-red-200 text-red-700 hover:bg-red-100 transition-colors cursor-pointer"
        >
          Thử lại
        </button>
      </div>
    )
  } else if (overview && !overview.has_active_template) {
    body = (
      <p className="py-16 text-center text-sm text-muted">
        Hồ sơ này chưa có mẫu tổng quan. Vui lòng liên hệ quản trị viên để được thiết lập.
      </p>
    )
  } else if (overview && sections.length === 0) {
    body = (
      <p className="py-16 text-center text-sm text-muted">
        Mẫu tổng quan hiện chưa có mục nào để hiển thị.
      </p>
    )
  } else if (overview) {
    body = (
      <div ref={contentRef} className="space-y-3">
        {sections.map((section) => (
          <OverviewSectionCard
            key={section.section_id}
            section={section}
            viewState={getSectionViewState(section, {
              awaiting: isAwaitingNewResult(section, pending),
              needsGeneration: overview.needs_generation,
            })}
            onRefresh={refreshSection}
          />
        ))}
      </div>
    )
  }

  return (
    <aside
      aria-label="Tổng quan hồ sơ"
      className="flex h-full w-[480px] shrink-0 flex-col border-l border-line bg-surface-elevated xl:w-[600px]"
    >
      <div className="flex items-center gap-2 border-b border-line px-4 py-2.5">
        <h2 className="flex-1 min-w-0 text-sm font-semibold text-heading">Tổng quan hồ sơ</h2>
        {overview?.has_active_template && sections.length > 0 && (
          <button
            type="button"
            onClick={refreshAll}
            disabled={anyBusy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-elevated px-2.5 py-1 text-xs font-medium text-heading hover:bg-surface disabled:opacity-50 disabled:cursor-not-allowed transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${anyBusy ? 'animate-spin' : ''}`} />
            Cập nhật tất cả
          </button>
        )}
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng Tổng quan"
          className="p-1.5 rounded-lg text-muted hover:text-heading hover:bg-surface transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
      <p className="px-4 pt-2 text-[11px] text-muted">
        Bôi đen một đoạn rồi bấm "Hỏi về đoạn này" để hỏi tiếp trong cuộc trò chuyện.
      </p>
      <div className="flex-1 min-h-0 overflow-y-auto px-4 py-3 space-y-3">
        {actionError && (
          <div
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50/90 px-3 py-2 text-xs text-red-700"
          >
            {actionError}
          </div>
        )}
        {body}
      </div>
      {selection && <SelectionAskButton selection={selection} onAsk={handleAsk} />}
    </aside>
  )
}
