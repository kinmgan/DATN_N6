import type {
  AppraisalConflictResolution,
  AppraisalDoc,
  AppraisalFieldView,
  AppraisalPageDetail,
  AppraisalScreeningItem,
  AppraisalSectionView,
  EnrichedCitationOut,
  FeedbackReason,
} from '@shared/index'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, ClipboardList, History, Loader2, MessageSquare, Printer, RefreshCw } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router'
import { AppraisalEditor, type AppraisalInsertRequest } from '@/components/appraisal/AppraisalEditor'
import { AskWidget, type AskWidgetContext } from '@/components/appraisal/AskWidget'
import { DisableFieldModal } from '@/components/appraisal/DisableFieldModal'
import { FlowStepper } from '@/components/appraisal/FlowStepper'
import { HistoryPanel } from '@/components/appraisal/HistoryPanel'
import { RegenerateModal } from '@/components/appraisal/RegenerateModal'
import { ScreeningBanner } from '@/components/appraisal/ScreeningBanner'
import { SelectionAskButton } from '@/components/appraisal/SelectionAskButton'
import { AppraisalContext, type AppraisalContextValue } from '@/components/appraisal/appraisalContext'
import { SCREENING_STYLE } from '@/components/appraisal/appraisalUtils'
import { citationToSidePanelTarget } from '@/components/investigation/citationUtils'
import { type SidePanelTarget, WorkspaceSidePanel } from '@/components/workspace/WorkspaceSidePanel'
import { useAppraisalPage } from '@/hooks/useAppraisalPage'
import { useTextSelection } from '@/hooks/useTextSelection'
import { getErrorMessage } from '@/lib/api-client'
import { appraisalDraftKey } from '@/lib/appraisalDraft'
import { appraisalService } from '@/services/appraisal.service'
import { workspaceService } from '@/services/workspace.service'
import { useAuthStore } from '@/stores/auth.store'

export default function WorkspaceAppraisalPage() {
  const { workspaceId, pageId } = useParams<{ workspaceId: string; pageId?: string }>()
  if (!workspaceId) return null
  return <AppraisalContent workspaceId={workspaceId} pageId={pageId} />
}

function AppraisalContent({ workspaceId, pageId }: { workspaceId: string; pageId?: string }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const userId = useAuthStore((state) => state.user?.user_id)
  const contentRef = useRef<HTMLDivElement | null>(null)
  const { selection, clear: clearSelection } = useTextSelection(contentRef)
  const [askContext, setAskContext] = useState<(AskWidgetContext & { id: number }) | null>(null)
  const [insertRequest, setInsertRequest] = useState<AppraisalInsertRequest | null>(null)
  const [sidePanelTarget, setSidePanelTarget] = useState<SidePanelTarget | null>(null)
  const [isSidePanelOpen, setIsSidePanelOpen] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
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

  const flowQuery = useQuery({
    queryKey: ['appraisal-flow', workspaceId],
    queryFn: () => appraisalService.getFlow(workspaceId),
    refetchInterval: 8000,
  })

  const pages = pagesQuery.data
  const activePageId = pageId ?? pages?.[0]?.page_id
  const page = useAppraisalPage(workspaceId, activePageId)
  const { markPending, invalidate, isBusy } = page

  // Mở một section từ banner sàng lọc: chuyển trang rồi cuộn tới khối khi trang đã tải
  const [scrollTarget, setScrollTarget] = useState<string | null>(null)
  useEffect(() => {
    if (!scrollTarget || !page.data || !page.data.sections[scrollTarget]) return
    const el = contentRef.current?.querySelector(`[data-block-id="${scrollTarget}"]`)
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' })
      setScrollTarget(null)
    }
  }, [scrollTarget, page.data])

  const openPage = useCallback(
    (targetPageId: string) => navigate(`/workspaces/${encodeURIComponent(workspaceId)}/appraisal/${targetPageId}`),
    [navigate, workspaceId],
  )

  const openScreeningSection = useCallback(
    (item: AppraisalScreeningItem) => {
      setScrollTarget(item.section_id)
      if (item.page_id !== activePageId) openPage(item.page_id)
    },
    [activePageId, openPage],
  )

  const continueAfterScreening = useCallback(async () => {
    setActionError(null)
    try {
      await appraisalService.continueAfterScreening(workspaceId)
    } catch (error) {
      setActionError(getErrorMessage(error, 'Không thể sinh tiếp các trang.'))
    } finally {
      void queryClient.invalidateQueries({ queryKey: ['appraisal-flow', workspaceId] })
      void queryClient.invalidateQueries({ queryKey: ['appraisal-pages', workspaceId] })
    }
  }, [queryClient, workspaceId])

  const handleSave = useCallback(
    async (baseVersion: number, doc: AppraisalDoc, resolution?: AppraisalConflictResolution) => {
      if (!activePageId) throw new Error('Trang chưa sẵn sàng')
      const result = await appraisalService.savePage(workspaceId, activePageId, baseVersion, doc, resolution)
      if (!result.saved) return result
      // Cập nhật cache để mở lại trang không hiện nội dung trước khi lưu
      queryClient.setQueryData<AppraisalPageDetail>(['appraisal-page', workspaceId, activePageId], (old) =>
        old && old.version_no <= result.version_no ? { ...old, version_no: result.version_no, doc: result.doc } : old,
      )
      void queryClient.invalidateQueries({ queryKey: ['appraisal-history', workspaceId, activePageId] })
      return result
    },
    [queryClient, activePageId, workspaceId],
  )

  const handleInsertHandled = useCallback((inserted: boolean) => {
    setInsertRequest(null)
    if (!inserted) setActionError('Không tìm thấy mục trên trang hiện tại để chèn.')
  }, [])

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
    (sel: { text: string; source: string; sectionId?: string }) => {
      setAskContext((prev) => ({ text: sel.text, source: sel.source, sectionId: sel.sectionId, id: (prev?.id ?? 0) + 1 }))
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
      const generationId = disabling.section.generation?.generation_id ?? null
      await appraisalService.disableField(workspaceId, disabling.field.field_id, generationId, reasons, comment)
      setDisabling(null)
      await invalidate()
    } catch (error) {
      setModalError(getErrorMessage(error, 'Không thể vô hiệu hóa field.'))
      void invalidate()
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
  } else if (page.data && ctxValue && userId) {
    body = (
      <AppraisalContext.Provider value={ctxValue}>
        <div ref={contentRef}>
          <AppraisalEditor
            key={`${page.data.page_id}`}
            serverDoc={page.data.doc}
            serverVersion={page.data.version_no}
            readOnly={readOnly}
            draftKey={appraisalDraftKey(userId, workspaceId, page.data.page_id)}
            userId={userId}
            onSave={handleSave}
            insertRequest={insertRequest}
            onInsertHandled={handleInsertHandled}
          />
        </div>
      </AppraisalContext.Provider>
    )
  }

  const insertToReport = (sectionId: string, paragraphs: string[]): boolean => {
    if (readOnly || !page.data?.sections[sectionId]) {
      setActionError(readOnly ? 'Hồ sơ đã đóng, không thể chèn vào tờ trình.' : 'Mục này nằm ở trang khác. Mở lại trang chứa mục rồi chèn.')
      return false
    }
    setActionError(null)
    setInsertRequest((prev) => ({ id: (prev?.id ?? 0) + 1, sectionId, paragraphs }))
    return true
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

          {flowQuery.data && pages && pages.length > 0 && (
            <div className="space-y-2">
              <FlowStepper
                steps={flowQuery.data.steps}
                activePageId={activePageId}
                screeningLabel={
                  flowQuery.data.screening.items.length > 0 && flowQuery.data.screening.finished
                    ? SCREENING_STYLE[flowQuery.data.screening.result]
                    : null
                }
                onOpenPage={openPage}
              />
              <ScreeningBanner
                screening={flowQuery.data.screening}
                readOnly={readOnly}
                onOpenSection={openScreeningSection}
                onContinue={continueAfterScreening}
              />
            </div>
          )}

          {pages && pages.length > 1 && (
            <nav className="flex flex-nowrap gap-1 overflow-x-auto border-b border-line appraisal-noprint" aria-label="Các trang thẩm định">
              {pages.map((p) => (
                <button
                  key={p.page_id}
                  type="button"
                  onClick={() => openPage(p.page_id)}
                  className={`shrink-0 whitespace-nowrap px-3.5 py-2 text-sm -mb-px border-b-2 cursor-pointer transition-colors ${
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
        <AskWidget key={askContext.id} workspaceId={workspaceId} context={askContext} onClose={() => setAskContext(null)} onSelectCitation={handleSelectCitation} onInsertToReport={insertToReport} />
      )}
      {regen && <RegenerateModal section={regen} submitting={submitting} error={modalError} onSubmit={submitRegenerate} onClose={() => setRegen(null)} />}
      {disabling && <DisableFieldModal field={disabling.field} generated={disabling.section.generation !== null} submitting={submitting} error={modalError} onSubmit={submitDisable} onClose={() => setDisabling(null)} />}
      {isSidePanelOpen && (
        <WorkspaceSidePanel workspaceId={workspaceId} target={sidePanelTarget} onClose={() => { setIsSidePanelOpen(false); setSidePanelTarget(null) }} />
      )}
    </div>
  )
}
