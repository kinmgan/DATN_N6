import type {
  AppraisalDoc,
  AppraisalFieldView,
  AppraisalSectionView,
  EnrichedCitationOut,
  FeedbackReason,
} from '@shared/index'
import { useQuery } from '@tanstack/react-query'
import { AlertCircle, ClipboardList, History, Loader2, MessageSquare, Printer, RefreshCw } from 'lucide-react'
import { useCallback, useMemo, useRef, useState } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router'
import { AppraisalEditor, type SaveState } from '@/components/appraisal/AppraisalEditor'
import { AskWidget, type AskWidgetContext } from '@/components/appraisal/AskWidget'
import { DisableFieldModal } from '@/components/appraisal/DisableFieldModal'
import { HistoryPanel } from '@/components/appraisal/HistoryPanel'
import { RegenerateModal } from '@/components/appraisal/RegenerateModal'
import { SelectionAskButton } from '@/components/appraisal/SelectionAskButton'
import { AppraisalContext, type AppraisalContextValue } from '@/components/appraisal/appraisalContext'
import { citationToSidePanelTarget } from '@/components/investigation/citationUtils'
import { type SidePanelTarget, WorkspaceSidePanel } from '@/components/workspace/WorkspaceSidePanel'
import { useAppraisalPage } from '@/hooks/useAppraisalPage'
import { useTextSelection } from '@/hooks/useTextSelection'
import { getErrorMessage } from '@/lib/api-client'
import { appraisalService } from '@/services/appraisal.service'
import { workspaceService } from '@/services/workspace.service'

export default function WorkspaceAppraisalPage() {
  const { workspaceId, pageId } = useParams<{ workspaceId: string; pageId?: string }>()
  if (!workspaceId) return null
  return <AppraisalContent workspaceId={workspaceId} pageId={pageId} />
}

const SAVE_TEXT: Record<SaveState, string> = {
  saved: 'Đã lưu',
  dirty: 'Chưa lưu...',
  saving: 'Đang lưu...',
  error: 'Lưu lỗi, sẽ thử lại',
}

function AppraisalContent({ workspaceId, pageId }: { workspaceId: string; pageId?: string }) {
  const navigate = useNavigate()
  const contentRef = useRef<HTMLDivElement | null>(null)
  const { selection, clear: clearSelection } = useTextSelection(contentRef)
  const [askContext, setAskContext] = useState<(AskWidgetContext & { id: number }) | null>(null)
  const [sidePanelTarget, setSidePanelTarget] = useState<SidePanelTarget | null>(null)
  const [isSidePanelOpen, setIsSidePanelOpen] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const versionRef = useRef<{ pageId: string; version: number } | null>(null)
  const [saveState, setSaveState] = useState<SaveState>('saved')
  const [actionError, setActionError] = useState<string | null>(null)
  const [regen, setRegen] = useState<AppraisalSectionView | null>(null)
  const [disabling, setDisabling] = useState<{ section: AppraisalSectionView; field: AppraisalFieldView } | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [modalError, setModalError] = useState<string | null>(null)

  const workspaceQuery = useQuery({
    queryKey: ['workspace', workspaceId],
    queryFn: () => workspaceService.getWorkspace(workspaceId),
  })
  const pagesQuery = useQuery({
    queryKey: ['appraisal-pages', workspaceId],
    queryFn: () => appraisalService.listPages(workspaceId),
    refetchInterval: 8000,
  })

  const pages = pagesQuery.data
  const activePageId = pageId ?? pages?.[0]?.page_id
  const page = useAppraisalPage(workspaceId, activePageId)
  const { markPending, invalidate, isBusy } = page

  const handleSave = useCallback(
    async (doc: AppraisalDoc) => {
      const detail = page.data
      if (!detail || !activePageId) throw new Error('Trang chưa sẵn sàng')
      const base = versionRef.current?.pageId === activePageId ? versionRef.current.version : detail.version_no
      const result = await appraisalService.savePage(workspaceId, activePageId, base, doc)
      versionRef.current = { pageId: activePageId, version: result.version_no }
      return result
    },
    [page.data, activePageId, workspaceId],
  )

  const handleSelectCitation = useCallback((citation: EnrichedCitationOut) => {
    const target = citationToSidePanelTarget(citation)
    if (!target) {
      setActionError('Không thể mở nguồn này (thiếu thông tin tài liệu).')
      return
    }
    setSidePanelTarget(target)
    setIsSidePanelOpen(true)
  }, [])

  const handleAsk = useCallback(
    (sel: { text: string; source: string }) => {
      setAskContext((prev) => ({ text: sel.text, source: sel.source, id: (prev?.id ?? 0) + 1 }))
      clearSelection()
    },
    [clearSelection],
  )

  const submitRegenerate = async (hint: string | undefined) => {
    if (!regen) return
    setSubmitting(true)
    setModalError(null)
    try {
      await appraisalService.generateSection(workspaceId, regen.section_id, hint)
      markPending(regen.section_id, regen.generation?.generation_id ?? null)
      setRegen(null)
      void invalidate()
    } catch (error) {
      setModalError(getErrorMessage(error, 'Không thể yêu cầu sinh lại.'))
    } finally {
      setSubmitting(false)
    }
  }

  const submitDisable = async (reasons: FeedbackReason[], comment: string) => {
    if (!disabling) return
    setSubmitting(true)
    setModalError(null)
    try {
      await appraisalService.disableField(workspaceId, disabling.field.field_id, reasons, comment)
      setDisabling(null)
      await invalidate()
    } catch (error) {
      setModalError(getErrorMessage(error, 'Không thể vô hiệu hóa field.'))
    } finally {
      setSubmitting(false)
    }
  }

  const enableField = useCallback(
    async (field: AppraisalFieldView) => {
      try {
        await appraisalService.enableField(workspaceId, field.field_id)
        await invalidate()
      } catch (error) {
        setActionError(getErrorMessage(error, 'Không thể bật lại field.'))
      }
    },
    [workspaceId, invalidate],
  )

  const refreshPage = async () => {
    if (!activePageId) return
    setActionError(null)
    try {
      const out = await appraisalService.refreshPage(workspaceId, activePageId)
      const sections = page.data?.sections ?? {}
      for (const id of out.accepted) markPending(id, sections[id]?.generation?.generation_id ?? null)
      void invalidate()
    } catch (error) {
      setActionError(getErrorMessage(error, 'Không thể cập nhật trang.'))
    }
  }

  const readOnly = page.data?.read_only ?? true
  const ctxValue: AppraisalContextValue | null = useMemo(
    () =>
      page.data
        ? {
            workspaceId,
            readOnly,
            sections: page.data.sections,
            isBusy,
            onRegenerate: (s) => {
              setModalError(null)
              setRegen(s)
            },
            onDisableField: (section, field) => {
              setModalError(null)
              setDisabling({ section, field })
            },
            onEnableField: (f) => void enableField(f),
            onSelectCitation: handleSelectCitation,
          }
        : null,
    [page.data, readOnly, workspaceId, enableField, handleSelectCitation, isBusy],
  )

  if (pagesQuery.data && pagesQuery.data.length > 0 && !pageId) {
    return <Navigate to={`/workspaces/${encodeURIComponent(workspaceId)}/appraisal/${pagesQuery.data[0].page_id}`} replace />
  }

  let body: React.ReactNode
  if (pagesQuery.isLoading || page.isLoading) {
    body = (
      <div className="py-20 flex flex-col items-center gap-3 text-sm text-muted">
        <Loader2 className="w-5 h-5 animate-spin text-accent" />
        Đang tải trang thẩm định...
      </div>
    )
  } else if (pagesQuery.isError || (page.isError && !page.data)) {
    body = (
      <div role="alert" className="my-12 max-w-md mx-auto rounded-2xl border border-red-200 bg-red-50/90 p-5 text-sm text-red-700 space-y-3">
        <div className="flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          {getErrorMessage(pagesQuery.error ?? page.error, 'Không thể tải trang thẩm định.')}
        </div>
        <button type="button" onClick={() => { void pagesQuery.refetch(); void page.refetch() }} className="px-3.5 py-1.5 rounded-lg text-xs font-medium bg-surface-elevated border border-red-200 hover:bg-red-100 cursor-pointer">
          Thử lại
        </button>
      </div>
    )
  } else if (pages && pages.length === 0) {
    body = (
      <div className="py-20 text-center text-sm text-muted">
        Hồ sơ này chưa có mẫu thẩm định. Vui lòng liên hệ quản trị viên để được thiết lập.
      </div>
    )
  } else if (page.data && ctxValue) {
    body = (
      <AppraisalContext.Provider value={ctxValue}>
        <div ref={contentRef}>
          <AppraisalEditor
            key={`${page.data.page_id}`}
            initialDoc={page.data.doc}
            readOnly={readOnly}
            onSave={handleSave}
            onSaveStateChange={(state) => setSaveState(state)}
          />
        </div>
      </AppraisalContext.Provider>
    )
  }

  const anyBusy = page.data ? Object.keys(page.data.sections).some((id) => isBusy(id)) : false

  return (
    <div className="h-full flex overflow-hidden bg-surface-elevated appraisal-print-root print:block">
      <div className="flex-1 min-w-0 overflow-y-auto px-4 sm:px-8 py-6 appraisal-print-root">
        <div className="max-w-5xl mx-auto space-y-5">
          <header className="flex flex-wrap items-end justify-between gap-3 appraisal-noprint">
            <div className="min-w-0 space-y-1.5">
              <div className="inline-flex items-center gap-1.5 rounded-full border border-accent/50 bg-champagne-light px-2.5 py-0.5 text-xs font-semibold text-heading">
                <ClipboardList className="w-3.5 h-3.5 text-brand shrink-0" />
                <span>Báo cáo thẩm định tín dụng</span>
              </div>
              <h1 className="text-2xl font-semibold tracking-tight text-heading truncate">
                {workspaceQuery.data?.title ?? 'Hồ sơ thẩm định'}
              </h1>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {!readOnly && page.data && (
                <span className={`text-xs ${saveState === 'error' ? 'text-red-600' : 'text-muted'}`}>{SAVE_TEXT[saveState]}</span>
              )}
              {readOnly && page.data && <span className="text-xs rounded-full border border-line bg-surface px-2 py-0.5 text-muted">Hồ sơ đã đóng · chỉ đọc</span>}
              <Link
                to={`/workspaces/${encodeURIComponent(workspaceId)}`}
                className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-heading hover:bg-platinum/60 transition-colors"
              >
                <MessageSquare className="w-3.5 h-3.5 text-brand" />
                <span>Hỏi đáp & Tra cứu</span>
              </Link>
              <button type="button" onClick={() => setHistoryOpen((o) => !o)} className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-elevated px-3 py-1.5 text-xs font-medium text-heading hover:bg-surface cursor-pointer">
                <History className="w-3.5 h-3.5" /> Lịch sử
              </button>
              <button type="button" onClick={() => window.print()} className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-elevated px-3 py-1.5 text-xs font-medium text-heading hover:bg-surface cursor-pointer">
                <Printer className="w-3.5 h-3.5" /> In
              </button>
              {!readOnly && page.data && (
                <button type="button" onClick={refreshPage} disabled={anyBusy} className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-elevated px-3 py-1.5 text-xs font-medium text-heading hover:bg-surface disabled:opacity-50 cursor-pointer">
                  <RefreshCw className={`w-3.5 h-3.5 ${anyBusy ? 'animate-spin' : ''}`} /> Cập nhật trang
                </button>
              )}
            </div>
          </header>

          {pages && pages.length > 1 && (
            <nav className="flex flex-wrap gap-1 border-b border-line appraisal-noprint" aria-label="Các trang thẩm định">
              {pages.map((p) => (
                <button
                  key={p.page_id}
                  type="button"
                  onClick={() => navigate(`/workspaces/${encodeURIComponent(workspaceId)}/appraisal/${p.page_id}`)}
                  className={`px-3.5 py-2 text-sm -mb-px border-b-2 cursor-pointer transition-colors ${
                    p.page_id === activePageId ? 'border-brand font-semibold text-heading' : 'border-transparent text-muted hover:text-heading'
                  }`}
                >
                  {p.title}
                  {p.has_labels && <span className="ml-1.5 inline-block w-1.5 h-1.5 rounded-full bg-amber-500 align-middle" />}
                </button>
              ))}
            </nav>
          )}

          {actionError && (
            <div role="alert" className="rounded-xl border border-red-200 bg-red-50/90 px-3.5 py-2 text-xs text-red-700 appraisal-noprint">{actionError}</div>
          )}

          {body}
        </div>
      </div>

      {historyOpen && activePageId && (
        <HistoryPanel workspaceId={workspaceId} pageId={activePageId} onClose={() => setHistoryOpen(false)} />
      )}

      {selection && <SelectionAskButton selection={selection} onAsk={handleAsk} />}
      {askContext && (
        <AskWidget key={askContext.id} workspaceId={workspaceId} context={askContext} onClose={() => setAskContext(null)} onSelectCitation={handleSelectCitation} />
      )}
      {regen && <RegenerateModal section={regen} submitting={submitting} error={modalError} onSubmit={submitRegenerate} onClose={() => setRegen(null)} />}
      {disabling && <DisableFieldModal field={disabling.field} submitting={submitting} error={modalError} onSubmit={submitDisable} onClose={() => setDisabling(null)} />}
      {isSidePanelOpen && (
        <WorkspaceSidePanel workspaceId={workspaceId} target={sidePanelTarget} onClose={() => { setIsSidePanelOpen(false); setSidePanelTarget(null) }} />
      )}
    </div>
  )
}
