import type { EnrichedCitationOut } from '@shared/index'
import { useQuery } from '@tanstack/react-query'
import { AlertCircle, ArrowLeft, Loader2, RefreshCw } from 'lucide-react'
import { useCallback, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import { citationToSidePanelTarget } from '@/components/investigation/citationUtils'
import { AskWidget, type AskWidgetContext } from '@/components/overview/AskWidget'
import { OverviewGrid } from '@/components/overview/OverviewGrid'
import { OverviewSectionCard } from '@/components/overview/OverviewSectionCard'
import { OverviewToc } from '@/components/overview/OverviewToc'
import { SelectionAskButton } from '@/components/overview/SelectionAskButton'
import { getSectionViewState, isAwaitingNewResult } from '@/components/overview/overviewUtils'
import {
  type SidePanelTarget,
  WorkspaceSidePanel,
} from '@/components/workspace/WorkspaceSidePanel'
import { useOverview } from '@/hooks/useOverview'
import { useTextSelection } from '@/hooks/useTextSelection'
import { getErrorMessage } from '@/lib/api-client'
import { workspaceService } from '@/services/workspace.service'

export default function WorkspaceOverviewPage() {
  const { workspaceId } = useParams<{ workspaceId: string }>()
  if (!workspaceId) return null
  return <OverviewContent workspaceId={workspaceId} />
}

function OverviewContent({ workspaceId }: { workspaceId: string }) {
  const [sidePanelTarget, setSidePanelTarget] = useState<SidePanelTarget | null>(null)
  const [isSidePanelOpen, setIsSidePanelOpen] = useState(false)
  const contentRef = useRef<HTMLDivElement | null>(null)
  const [askContext, setAskContext] = useState<(AskWidgetContext & { id: number }) | null>(null)
  const { selection, clear: clearSelection } = useTextSelection(contentRef)

  const workspaceQuery = useQuery({
    queryKey: ['workspace', workspaceId],
    queryFn: () => workspaceService.getWorkspace(workspaceId),
  })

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
    setActionError,
    refreshSection: handleRefresh,
    refreshAll: handleRefreshAll,
  } = useOverview(workspaceId)

  const handleSelectCitation = useCallback((citation: EnrichedCitationOut) => {
    const target = citationToSidePanelTarget(citation)
    if (!target) {
      setActionError('Không thể mở nguồn này (thiếu thông tin tài liệu).')
      return
    }
    setSidePanelTarget(target)
    setIsSidePanelOpen(true)
  }, [setActionError])

  const handleAsk = useCallback(
    (sel: { text: string; source: string }) => {
      // Chỉ một khung hỏi nhanh: câu hỏi mới thay thế khung đang mở
      setAskContext((prev) => ({ text: sel.text, source: sel.source, id: (prev?.id ?? 0) + 1 }))
      clearSelection()
    },
    [clearSelection],
  )

  const workspaceTitle = workspaceQuery.data?.title ?? 'Hồ sơ'

  let body: React.ReactNode
  if (isLoading) {
    body = (
      <div className="py-20 flex flex-col items-center gap-3 text-sm text-muted">
        <Loader2 className="w-5 h-5 animate-spin text-accent" />
        <span>Đang tải tổng quan hồ sơ...</span>
      </div>
    )
  } else if (isError && !overview) {
    body = (
      <div
        role="alert"
        className="my-12 max-w-md mx-auto rounded-2xl border border-red-200 bg-red-50/90 p-5 text-sm text-red-700 space-y-3"
      >
        <div className="flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>
            {getErrorMessage(error, 'Không thể tải tổng quan hồ sơ.')}
          </span>
        </div>
        <button
          type="button"
          onClick={() => refetch()}
          className="px-3.5 py-1.5 rounded-lg text-xs font-medium bg-white border border-red-200 text-red-700 hover:bg-red-100 transition-colors cursor-pointer"
        >
          Thử lại
        </button>
      </div>
    )
  } else if (overview && !overview.has_active_template) {
    body = (
      <div className="py-20 text-center text-sm text-muted">
        Hồ sơ này chưa có mẫu tổng quan. Vui lòng liên hệ quản trị viên để được thiết lập.
      </div>
    )
  } else if (overview && sections.length === 0) {
    body = (
      <div className="py-20 text-center text-sm text-muted">
        Mẫu tổng quan hiện chưa có mục nào để hiển thị.
      </div>
    )
  } else if (overview) {
    body = (
      <div className="flex gap-6 items-start">
        <aside className="hidden lg:block w-48 shrink-0 sticky top-4">
          <OverviewToc sections={sections} />
        </aside>
        <div ref={contentRef} className="flex-1 min-w-0">
          <OverviewGrid
            sections={sections}
            renderSection={(section) => (
              <OverviewSectionCard
                section={section}
                viewState={getSectionViewState(section, {
                  awaiting: isAwaitingNewResult(section, pending),
                  needsGeneration: overview.needs_generation,
                })}
                onRefresh={handleRefresh}
              />
            )}
          />
        </div>
      </div>
    )
  }

  return (
    <div className="h-full flex overflow-hidden bg-page">
      <div className="flex-1 min-w-0 overflow-y-auto px-4 sm:px-8 py-6">
        <div className="max-w-6xl mx-auto space-y-5">
          <header className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0 space-y-1">
              <Link
                to={`/workspaces/${encodeURIComponent(workspaceId)}`}
                className="inline-flex items-center gap-1 text-xs text-muted hover:text-heading transition-colors"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                Quay lại hồ sơ
              </Link>
              <h1 className="text-2xl font-semibold tracking-tight text-heading truncate">
                Tổng quan · {workspaceTitle}
              </h1>
            </div>
            {overview?.has_active_template && sections.length > 0 && (
              <button
                type="button"
                onClick={handleRefreshAll}
                disabled={anyBusy}
                className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-elevated px-3 py-1.5 text-xs font-medium text-heading hover:bg-surface disabled:opacity-50 disabled:cursor-not-allowed transition-colors cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${anyBusy ? 'animate-spin' : ''}`} />
                Cập nhật tất cả
              </button>
            )}
          </header>

          {actionError && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50/90 px-3.5 py-2 text-xs text-red-700"
            >
              {actionError}
            </div>
          )}

          {body}
        </div>
      </div>

      {selection && <SelectionAskButton selection={selection} onAsk={handleAsk} />}

      {askContext && (
        <AskWidget
          key={askContext.id}
          workspaceId={workspaceId}
          context={askContext}
          onClose={() => setAskContext(null)}
          onSelectCitation={handleSelectCitation}
        />
      )}

      {isSidePanelOpen && (
        <WorkspaceSidePanel
          workspaceId={workspaceId}
          target={sidePanelTarget}
          onClose={() => {
            setIsSidePanelOpen(false)
            setSidePanelTarget(null)
          }}
        />
      )}
    </div>
  )
}
