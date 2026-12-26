import type {
  AppraisalConflictResolution,
  AppraisalDoc,
  AppraisalDocNode,
  AppraisalFieldView,
  AppraisalPageDetail,
  AppraisalSectionView,
  AppraisalStage,
  AppraisalVerdictItem,
  EnrichedCitationOut,
  FeedbackReason,
} from '@shared/index'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, ArrowLeft, History, Loader2, MessageSquare, PanelLeftOpen, RefreshCw, Save } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router'
import type { ConclusionDecision } from '@/components/appraisal/AnalystConclusionNodeView'
import {
  AppraisalEditor,
  type AppraisalInsertRequest,
  type AppraisalSaveState,
} from '@/components/appraisal/AppraisalEditor'
import {
  AppraisalPrintDocument,
  type AppraisalPrintData,
  type AppraisalPrintGroup,
} from '@/components/appraisal/AppraisalPrintDocument'
import { AskWidget, type AskWidgetContext } from '@/components/appraisal/AskWidget'
import type { AppraisalRestoreState, ThreadNavigationState } from '@/components/appraisal/askWidgetUtils'
import { DisableFieldModal } from '@/components/appraisal/DisableFieldModal'
import { HistoryPanel } from '@/components/appraisal/HistoryPanel'
import { OverrideVerdictModal } from '@/components/appraisal/OverrideVerdictModal'
import { RegenerateModal } from '@/components/appraisal/RegenerateModal'
import { SelectionAskButton } from '@/components/appraisal/SelectionAskButton'
import { StagePanel } from '@/components/appraisal/StagePanel'
import { StageRail } from '@/components/appraisal/StageRail'
import { AppraisalContext, type AppraisalContextValue } from '@/components/appraisal/appraisalContext'
import { citationToSidePanelTarget } from '@/components/investigation/citationUtils'
import { type SidePanelTarget, WorkspaceSidePanel } from '@/components/workspace/WorkspaceSidePanel'
import { useAppraisalPage } from '@/hooks/useAppraisalPage'
import { useTextSelection } from '@/hooks/useTextSelection'
import { getErrorMessage } from '@/lib/api-client'
import { appraisalDraftKey, readAppraisalDraft } from '@/lib/appraisalDraft'
import { appraisalService } from '@/services/appraisal.service'
import { workspaceService } from '@/services/workspace.service'
import { useAuthStore } from '@/stores/auth.store'
import { useConversationStore } from '@/stores/conversation.store'
import { useWorkspaceStore } from '@/stores/workspace.store'

function extractDocConclusion(doc: AppraisalDoc | undefined): {
  hasConclusion: boolean
  decision: ConclusionDecision | null
} {
  if (!doc?.content) return { hasConclusion: false, decision: null }
  for (const node of doc.content) {
    if (node.type === 'analystConclusion') {
      const dec = node.attrs?.decision
      const decision: ConclusionDecision | null =
        dec === 'APPROVE' || dec === 'CONDITIONAL' || dec === 'REJECT' ? dec : null
      return { hasConclusion: true, decision }
    }
  }
  const hasHeading = doc.content.some((node) => {
    if (node.type !== 'heading') return false
    const text = (node.content ?? []).map((c) => c.text ?? '').join('').trim().toLowerCase()
    return text.startsWith('kết luận')
  })
  return { hasConclusion: hasHeading, decision: null }
}

export default function WorkspaceAppraisalPage() {
  const { workspaceId, pageId } = useParams<{ workspaceId: string; pageId?: string }>()
  const setSidebarOpen = useWorkspaceStore((state) => state.setSidebarOpen)

  // Ở trang báo cáo thẩm định, tự động thu gọn sidebar ngoài để nhường không gian cho thanh tiến trình & tờ trình
  useEffect(() => {
    setSidebarOpen(false)
  }, [setSidebarOpen])

  if (!workspaceId) return null
  return <AppraisalContent workspaceId={workspaceId} pageId={pageId} />
}

function AppraisalContent({ workspaceId, pageId }: { workspaceId: string; pageId?: string }) {
  const navigate = useNavigate()
  const location = useLocation()
  const queryClient = useQueryClient()
  const authUser = useAuthStore((state) => state.user)
  const userId = authUser?.user_id
  const isSidebarOpen = useWorkspaceStore((state) => state.isSidebarOpen)
  const setSidebarOpen = useWorkspaceStore((state) => state.setSidebarOpen)
  const contentRef = useRef<HTMLDivElement | null>(null)
  const scrollContainerRef = useRef<HTMLDivElement | null>(null)
  const { selection, clear: clearSelection } = useTextSelection(contentRef)
  const [askSession, setAskSession] = useState<{
    id: number
    context: AskWidgetContext
    threadId: string | null
  } | null>(null)
  const [isAskOpen, setIsAskOpen] = useState(false)
  const [pendingRestoreScrollTop, setPendingRestoreScrollTop] = useState<number | null>(null)
  const [insertRequest, setInsertRequest] = useState<AppraisalInsertRequest | null>(null)
  const [sidePanelTarget, setSidePanelTarget] = useState<SidePanelTarget | null>(null)
  const [isSidePanelOpen, setIsSidePanelOpen] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)
  const [regen, setRegen] = useState<AppraisalSectionView | null>(null)
  const [disabling, setDisabling] = useState<{ section: AppraisalSectionView; field: AppraisalFieldView } | null>(null)
  const [overriding, setOverriding] = useState<{ section: AppraisalSectionView; field: AppraisalFieldView } | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [modalError, setModalError] = useState<string | null>(null)
  const [isPreparingPrint, setIsPreparingPrint] = useState(false)
  const [editorSaveState, setEditorSaveState] = useState<AppraisalSaveState | null>(null)
  const [printData, setPrintData] = useState<AppraisalPrintData | null>(null)

  const isAskStreaming = useConversationStore((s) =>
    askSession?.threadId ? Boolean(s.streamsByThread[askSession.threadId]?.isSendingTurn) : false,
  )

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
  const stages = flowQuery.data?.stages
  const brief = flowQuery.data?.brief ?? null
  const activeStage: AppraisalStage | undefined =
    stages?.find((s) => activePageId !== undefined && s.page_ids.includes(activePageId)) ?? stages?.[0]
  const stageLocked = activeStage?.locked ?? false
  // Giai đoạn đang khóa: không tải nội dung trang
  const page = useAppraisalPage(workspaceId, stageLocked ? undefined : activePageId)
  const { markPending, invalidate, isBusy } = page

  const [liveConclusion, setLiveConclusion] = useState<{
    pageId: string
    hasConclusion: boolean
    decision: ConclusionDecision | null
  } | null>(null)
  const docConclusion = useMemo(() => extractDocConclusion(page.data?.doc), [page.data?.doc])
  const liveForCurrentPage =
    activeStage?.stage === 4 && activePageId !== undefined && liveConclusion?.pageId === activePageId
      ? liveConclusion
      : null
  const hasConclusion = liveForCurrentPage
    ? liveForCurrentPage.hasConclusion
    : Boolean(brief?.has_conclusion || docConclusion.hasConclusion)
  const conclusionDecision: ConclusionDecision | null = liveForCurrentPage
    ? liveForCurrentPage.decision
    : (docConclusion.decision ?? brief?.conclusion_decision ?? null)
  const effectiveBrief = brief
    ? { ...brief, has_conclusion: hasConclusion, conclusion_decision: conclusionDecision }
    : null

  // Mở một section từ kết luận giai đoạn: chuyển trang rồi cuộn tới khối khi trang đã tải
  const [scrollTarget, setScrollTarget] = useState<string | null>(null)
  const scrollToConclusionPendingRef = useRef(false)
  useEffect(() => {
    if (!scrollTarget || !page.data || !page.data.sections[scrollTarget]) return
    const el =
      contentRef.current?.querySelector(`[data-block-id="${scrollTarget}"]`) ??
      contentRef.current?.querySelector(`[data-selection-section-id="${scrollTarget}"]`)
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' })
      setScrollTarget(null)
    }
  }, [scrollTarget, page.data])

  const scrollToConclusionHeading = useCallback((): boolean => {
    const conclusionEl = contentRef.current?.querySelector('[data-analyst-conclusion="true"]')
    if (conclusionEl) {
      conclusionEl.scrollIntoView({ behavior: 'smooth', block: 'start' })
      return true
    }
    const headings = contentRef.current?.querySelectorAll('h1, h2, h3, h4')
    if (!headings) return false
    for (const h of headings) {
      if ((h.textContent ?? '').trim().toLowerCase().startsWith('kết luận')) {
        h.scrollIntoView({ behavior: 'smooth', block: 'start' })
        return true
      }
    }
    return false
  }, [])

  useEffect(() => {
    if (!scrollToConclusionPendingRef.current || !page.data) return
    if (scrollToConclusionHeading()) {
      scrollToConclusionPendingRef.current = false
    }
  }, [page.data, scrollToConclusionHeading])

  // Khôi phục vị trí cuộn & phiên AskWidget khi quay lại từ màn hình hội thoại đầy đủ
  useEffect(() => {
    const state = location.state as AppraisalRestoreState | null
    const restore = state?.restoreAppraisal
    if (!restore) return
    if (restore.askSession) {
      const restored = restore.askSession
      setAskSession((prev) => ({
        id: (prev?.id ?? 0) + 1,
        context: restored.context,
        threadId: restored.threadId,
      }))
      setIsAskOpen(false)
    }
    if (typeof restore.scrollTop === 'number' && restore.scrollTop > 0) {
      setPendingRestoreScrollTop(restore.scrollTop)
    } else if (restore.sectionId) {
      setScrollTarget(restore.sectionId)
    }
    navigate(`${location.pathname}${location.search}`, { replace: true, state: null })
  }, [location.pathname, location.search, location.state, navigate])

  useEffect(() => {
    if (pendingRestoreScrollTop === null || !page.data) return
    const targetTop = pendingRestoreScrollTop
    let raf2 = 0
    const raf1 = window.requestAnimationFrame(() => {
      raf2 = window.requestAnimationFrame(() => {
        if (scrollContainerRef.current) {
          scrollContainerRef.current.scrollTop = targetTop
        }
        setPendingRestoreScrollTop(null)
      })
    })
    return () => {
      window.cancelAnimationFrame(raf1)
      window.cancelAnimationFrame(raf2)
    }
  }, [pendingRestoreScrollTop, page.data])

  const openPage = useCallback(
    (targetPageId: string) => navigate(`/workspaces/${encodeURIComponent(workspaceId)}/appraisal/${targetPageId}`),
    [navigate, workspaceId],
  )

  const openStage = useCallback(
    (stage: AppraisalStage) => {
      if (stage.locked || stage.page_ids.length === 0) return
      if (activePageId && stage.page_ids.includes(activePageId)) return
      openPage(stage.page_ids[0])
    },
    [activePageId, openPage],
  )

  const openVerdictSection = useCallback(
    (item: AppraisalVerdictItem) => {
      setScrollTarget(item.section_id)
      if (item.page_id !== activePageId) openPage(item.page_id)
    },
    [activePageId, openPage],
  )

  const openTargetSection = useCallback(
    (targetPageId: string, targetSectionId: string) => {
      setScrollTarget(targetSectionId)
      if (targetPageId !== activePageId) openPage(targetPageId)
    },
    [activePageId, openPage],
  )

  const handleConclusionChange = useCallback(
    (state: { hasConclusion: boolean; decision: ConclusionDecision | null }) => {
      if (!activePageId) return
      setLiveConclusion((prev) =>
        prev &&
        prev.pageId === activePageId &&
        prev.hasConclusion === state.hasConclusion &&
        prev.decision === state.decision
          ? prev
          : { pageId: activePageId, ...state },
      )
    },
    [activePageId],
  )

  const handleWriteConclusion = useCallback(
    (sectionId: string, decision?: ConclusionDecision) => {
      setActionError(null)
      const chosen = decision ?? 'CONDITIONAL'
      if (activePageId) setLiveConclusion({ pageId: activePageId, hasConclusion: true, decision: chosen })
      const conclusionNode: AppraisalDocNode = {
        type: 'analystConclusion',
        attrs: {
          decision: chosen,
          amount: brief?.requested_amount ?? '',
          term: brief?.loan_term_months ?? '',
          conditions: '',
          rationale: '',
        },
      }
      setInsertRequest((prev) => ({
        id: (prev?.id ?? 0) + 1,
        sectionId,
        nodes: [conclusionNode],
        focusAfter: false,
      }))
      window.requestAnimationFrame(() => {
        window.requestAnimationFrame(() => {
          scrollToConclusionHeading()
        })
      })
    },
    [activePageId, brief?.loan_term_months, brief?.requested_amount, scrollToConclusionHeading],
  )

  const handleScrollToConclusion = useCallback(() => {
    if (scrollToConclusionHeading()) return
    const targetPageId = brief?.assessment_page_id ?? brief?.clarification_page_id
    if (targetPageId && targetPageId !== activePageId) {
      scrollToConclusionPendingRef.current = true
      openPage(targetPageId)
    }
  }, [activePageId, brief?.assessment_page_id, brief?.clarification_page_id, openPage, scrollToConclusionHeading])

  const generatePending = useCallback(async () => {
    setActionError(null)
    try {
      await appraisalService.generatePending(workspaceId)
    } catch (error) {
      setActionError(getErrorMessage(error, 'Không thể sinh các mục còn thiếu.'))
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
      void queryClient.invalidateQueries({ queryKey: ['appraisal-flow', workspaceId] })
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
      setAskSession((prev) => ({
        id: (prev?.id ?? 0) + 1,
        context: { text: sel.text, source: sel.source, sectionId: sel.sectionId },
        threadId: null,
      }))
      setIsAskOpen(true)
      clearSelection()
    },
    [clearSelection],
  )

  const activePageTitle = useMemo(
    () => pages?.find((p) => p.page_id === activePageId)?.title ?? 'Trang thẩm định',
    [pages, activePageId],
  )

  const handleOpenAskFab = useCallback(() => {
    if (askSession) {
      setIsAskOpen(true)
      return
    }
    setAskSession({
      id: Date.now(),
      context: { text: '', source: activePageTitle },
      threadId: null,
    })
    setIsAskOpen(true)
  }, [askSession, activePageTitle])

  const handleOpenFullThread = useCallback(
    (targetThreadId: string, target: SidePanelTarget | null) => {
      const returnPathname = activePageId
        ? `/workspaces/${encodeURIComponent(workspaceId)}/appraisal/${encodeURIComponent(activePageId)}`
        : `/workspaces/${encodeURIComponent(workspaceId)}/appraisal`
      const navState: ThreadNavigationState = {
        initialSidePanelTarget: target,
        returnTo: {
          pathname: returnPathname,
          sectionId: askSession?.context.sectionId,
          scrollTop: scrollContainerRef.current?.scrollTop ?? 0,
          askSession: askSession
            ? { context: askSession.context, threadId: targetThreadId }
            : undefined,
        },
      }
      navigate(
        `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(targetThreadId)}`,
        { state: navState },
      )
    },
    [activePageId, askSession, navigate, workspaceId],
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
      void queryClient.invalidateQueries({ queryKey: ['appraisal-flow', workspaceId] })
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
        void queryClient.invalidateQueries({ queryKey: ['appraisal-flow', workspaceId] })
      } catch (error) {
        setActionError(getErrorMessage(error, 'Không thể bật lại field.'))
      }
    },
    [workspaceId, invalidate, queryClient],
  )

  const submitOverride = async (valueText: string, comment: string) => {
    if (!overriding) return
    setSubmitting(true)
    setModalError(null)
    try {
      const generationId = overriding.section.generation?.generation_id ?? null
      await appraisalService.overrideField(workspaceId, overriding.field.field_id, generationId, valueText, comment)
      setOverriding(null)
      await invalidate()
      void queryClient.invalidateQueries({ queryKey: ['appraisal-flow', workspaceId] })
    } catch (error) {
      setModalError(getErrorMessage(error, 'Không thể lưu đánh giá.'))
      void invalidate()
    } finally {
      setSubmitting(false)
    }
  }

  const revertOverride = useCallback(
    async (section: AppraisalSectionView, field: AppraisalFieldView) => {
      setActionError(null)
      try {
        const generationId = section.generation?.generation_id ?? null
        await appraisalService.overrideField(workspaceId, field.field_id, generationId, null, null)
        setOverriding(null)
        await invalidate()
        void queryClient.invalidateQueries({ queryKey: ['appraisal-flow', workspaceId] })
      } catch (error) {
        setActionError(getErrorMessage(error, 'Không thể khôi phục đánh giá AI.'))
      }
    },
    [workspaceId, invalidate, queryClient],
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

  useEffect(() => {
    if (!printData) return
    const handleAfterPrint = () => setPrintData(null)
    window.addEventListener('afterprint', handleAfterPrint)
    let raf2 = 0
    const raf1 = window.requestAnimationFrame(() => {
      raf2 = window.requestAnimationFrame(() => {
        window.print()
      })
    })

    return () => {
      window.removeEventListener('afterprint', handleAfterPrint)
      window.cancelAnimationFrame(raf1)
      window.cancelAnimationFrame(raf2)
    }
  }, [printData])

  const handlePrintAll = useCallback(async () => {
    if (isPreparingPrint) return
    setActionError(null)
    setIsPreparingPrint(true)
    try {
      const unlockedStages = (stages ?? []).filter((s) => !s.locked)
      const orderedPageIds: string[] = []
      if (unlockedStages.length > 0) {
        for (const st of unlockedStages) {
          for (const pid of st.page_ids) {
            if (!orderedPageIds.includes(pid)) orderedPageIds.push(pid)
          }
        }
      } else if (pages && pages.length > 0) {
        for (const p of pages) orderedPageIds.push(p.page_id)
      }

      if (orderedPageIds.length === 0) {
        setActionError('Chưa có trang thẩm định nào để in.')
        return
      }

      const details = await Promise.all(
        orderedPageIds.map((pid) =>
          queryClient.fetchQuery({
            queryKey: ['appraisal-page', workspaceId, pid],
            queryFn: () => appraisalService.getPage(workspaceId, pid),
            staleTime: 0,
          }),
        ),
      )

      const detailMap = new Map<string, AppraisalPageDetail>()
      for (const detail of details) {
        if (!detail.read_only && userId) {
          const draft = readAppraisalDraft(appraisalDraftKey(userId, workspaceId, detail.page_id))
          if (draft?.doc) {
            detailMap.set(detail.page_id, { ...detail, doc: draft.doc })
            continue
          }
        }
        detailMap.set(detail.page_id, detail)
      }

      const groups: AppraisalPrintGroup[] =
        unlockedStages.length > 0
          ? unlockedStages
              .map((st) => ({
                stage: st,
                pages: st.page_ids
                  .map((pid) => detailMap.get(pid))
                  .filter((p): p is AppraisalPageDetail => Boolean(p)),
              }))
              .filter((g) => g.pages.length > 0)
          : [{ stage: null, pages: details }]

      setPrintData({
        workspaceTitle: workspaceQuery.data?.title ?? 'Hồ sơ thẩm định',
        printedAt: new Date().toISOString(),
        printedBy: authUser?.username ?? '',
        stages: stages ?? [],
        groups,
      })
    } catch (error) {
      setActionError(getErrorMessage(error, 'Không thể tải đầy đủ các trang để in.'))
    } finally {
      setIsPreparingPrint(false)
    }
  }, [authUser, isPreparingPrint, pages, queryClient, stages, userId, workspaceId, workspaceQuery.data?.title])

  const readOnly = page.data?.read_only ?? true
  const ctxValue: AppraisalContextValue | null = useMemo(
    () =>
      page.data
        ? {
            workspaceId,
            readOnly,
            sections: page.data.sections,
            hasConclusion,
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
            onOverrideField: (section, field) => {
              setModalError(null)
              setOverriding({ section, field })
            },
            onRevertOverride: (section, field) => void revertOverride(section, field),
            onSelectCitation: handleSelectCitation,
            onWriteConclusion: handleWriteConclusion,
            onScrollToConclusion: handleScrollToConclusion,
          }
        : null,
    [
      page.data,
      readOnly,
      workspaceId,
      hasConclusion,
      enableField,
      revertOverride,
      handleSelectCitation,
      handleWriteConclusion,
      handleScrollToConclusion,
      isBusy,
    ],
  )

  // Danh sách section có cảnh báo trên trang hiện tại theo đúng thứ tự hiển thị trong tài liệu
  const activePageFlaggedSectionIds = useMemo(() => {
    if (!page.data) return []
    const sections = page.data.sections
    const orderedIds: string[] = []
    for (const node of page.data.doc.content ?? []) {
      const sid = typeof node.attrs?.sectionId === 'string' ? node.attrs.sectionId : null
      if (sid && sections[sid] && !orderedIds.includes(sid)) orderedIds.push(sid)
    }
    for (const sid of Object.keys(sections)) {
      if (!orderedIds.includes(sid)) orderedIds.push(sid)
    }
    return orderedIds.filter((sid) => {
      const s = sections[sid]
      return s && !s.deleted && (s.labels.length > 0 || s.status === 'FAILED')
    })
  }, [page.data])

  if (pagesQuery.data && pagesQuery.data.length > 0 && !pageId) {
    return <Navigate to={`/workspaces/${encodeURIComponent(workspaceId)}/appraisal/${pagesQuery.data[0].page_id}`} replace />
  }

  let body: React.ReactNode
  if (stageLocked) {
    body = null // StagePanel đã nêu lý do khóa
  } else if (pagesQuery.isLoading || page.isLoading) {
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
            onSaveStateChange={setEditorSaveState}
            onConclusionChange={handleConclusionChange}
          />
        </div>
      </AppraisalContext.Provider>
    )
  }

  const insertToReport = (sectionId: string, paragraphs: string[]): boolean => {
    if (readOnly || !page.data?.sections[sectionId]) {
      setActionError(readOnly ? 'Hồ sơ đã đóng, không thể chèn vào nội dung.' : 'Mục này nằm ở trang khác. Mở lại trang chứa mục rồi chèn.')
      return false
    }
    setActionError(null)
    setInsertRequest((prev) => ({ id: (prev?.id ?? 0) + 1, sectionId, paragraphs }))
    return true
  }

  // Tab: chỉ các trang của giai đoạn đang mở (chưa có luồng thì hiện mọi trang)
  const stageTabs = pages ? (activeStage ? pages.filter((p) => activeStage.page_ids.includes(p.page_id)) : pages) : []

  const anyBusy = page.data ? Object.keys(page.data.sections).some((id) => isBusy(id)) : false
  const hasStages = Boolean(stages && stages.length > 0 && activeStage)

  return (
    <>
    <div
      className={`relative h-full flex overflow-hidden bg-[#F0F4F3] appraisal-print-root print:bg-white ${
        printData ? 'print:hidden' : 'print:block'
      }`}
    >
      {hasStages && stages && activeStage && (
        <StageRail
          workspaceId={workspaceId}
          stages={stages}
          activeStage={activeStage.stage}
          brief={effectiveBrief}
          isSidebarOpen={isSidebarOpen}
          onOpenSidebar={() => setSidebarOpen(true)}
          onOpenStage={openStage}
          onPrint={() => void handlePrintAll()}
          isPrinting={isPreparingPrint}
        />
      )}

      <div className="flex-1 min-w-0 flex flex-col h-full overflow-hidden appraisal-print-root print:block print:h-auto">
        {/* Header cố định phía trên vùng tài liệu */}
        <header className="shrink-0 bg-white border-b border-slate-200/90 px-12 sm:px-14 appraisal-noprint">
          <div className="h-[64px] max-w-5xl mx-auto flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              {(!hasStages || !isSidebarOpen) && (
                <div className={`flex items-center gap-1.5 shrink-0 ${hasStages ? 'md:hidden' : ''}`}>
                  {!isSidebarOpen && (
                    <button
                      type="button"
                      onClick={() => setSidebarOpen(true)}
                      title="Mở danh sách hồ sơ"
                      aria-label="Mở danh sách hồ sơ"
                      className="p-1.5 rounded-lg border border-slate-200 bg-white text-slate-500 hover:text-slate-900 hover:bg-slate-50 transition-colors cursor-pointer"
                    >
                      <PanelLeftOpen className="w-4 h-4" />
                    </button>
                  )}
                  <Link
                    to={`/workspaces/${encodeURIComponent(workspaceId)}`}
                    onClick={() => {
                      if (window.innerWidth >= 768) setSidebarOpen(true)
                    }}
                    title="Quay lại hồ sơ"
                    className="p-1.5 rounded-lg text-slate-500 hover:text-slate-900 hover:bg-slate-100 transition-colors"
                  >
                    <ArrowLeft className="w-4 h-4" />
                  </Link>
                </div>
              )}

              <div className="min-w-0">
                <div className="flex items-center gap-2.5 min-w-0">
                  <h1 className="text-lg sm:text-[19px] font-semibold tracking-tight text-slate-900 truncate">
                    {workspaceQuery.data?.title ?? 'Hồ sơ thẩm định'}
                  </h1>
                  {readOnly && page.data && (
                    <span className="shrink-0 text-[11px] font-medium rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-slate-600">
                      Chỉ đọc
                    </span>
                  )}
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => setHistoryOpen((o) => !o)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                  historyOpen
                    ? 'border-[#123A4D]/30 bg-[#F0F6F9] text-[#123A4D]'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 hover:text-slate-950'
                }`}
              >
                <History className="w-3.5 h-3.5" />
                <span>Lịch sử</span>
              </button>
              {!readOnly && page.data && !stageLocked && (
                <button
                  type="button"
                  onClick={refreshPage}
                  disabled={anyBusy}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-slate-950 disabled:opacity-50 transition-colors cursor-pointer"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${anyBusy ? 'animate-spin' : ''}`} />
                  <span>Cập nhật trang</span>
                </button>
              )}
              {!readOnly && page.data && !stageLocked && editorSaveState && (
                <>
                  <span className="mx-0.5 h-4 w-px bg-slate-200" aria-hidden="true" />
                  <span
                    role="status"
                    title={editorSaveState.error ?? undefined}
                    className={`max-w-[180px] truncate text-xs ${
                      editorSaveState.error
                        ? 'text-red-600 font-medium'
                        : editorSaveState.dirty
                          ? 'text-amber-700 font-medium'
                          : 'text-slate-400'
                    }`}
                  >
                    {editorSaveState.saving
                      ? 'Đang lưu...'
                      : (editorSaveState.error ?? (editorSaveState.dirty ? 'Chưa lưu' : 'Đã lưu'))}
                  </span>
                  <button
                    type="button"
                    title="Lưu (Ctrl+S)"
                    disabled={!editorSaveState.dirty || editorSaveState.saving}
                    onClick={editorSaveState.save}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#123A4D] px-3 py-1.5 text-xs font-medium text-white shadow-2xs hover:bg-[#0D2B3A] disabled:opacity-45 disabled:cursor-not-allowed transition-colors cursor-pointer"
                  >
                    {editorSaveState.saving ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Save className="w-3.5 h-3.5" />
                    )}
                    <span>Lưu</span>
                  </button>
                </>
              )}
            </div>
          </div>

          {stageTabs.length > 1 && !stageLocked && (
            <nav
              className="max-w-5xl mx-auto flex flex-nowrap gap-1 overflow-x-auto -mb-px"
              aria-label="Các trang của giai đoạn"
            >
              {stageTabs.map((p, idx) => (
                <button
                  key={p.page_id}
                  type="button"
                  onClick={() => openPage(p.page_id)}
                  className={`shrink-0 whitespace-nowrap px-3.5 py-2.5 text-[13px] border-b-2 cursor-pointer transition-colors ${
                    p.page_id === activePageId
                      ? 'border-[#123A4D] font-semibold text-slate-900'
                      : 'border-transparent text-slate-500 hover:text-slate-900'
                  }`}
                >
                  {activeStage?.stage === 3 && (
                    <span className="mr-1.5 text-[11px] font-normal text-slate-400 tabular-nums">{idx + 1}.</span>
                  )}
                  {p.title}
                  {p.has_labels && (
                    <span
                      title="Có mục cần lưu ý"
                      className="ml-1.5 inline-block w-1.5 h-1.5 rounded-full bg-amber-500 align-middle"
                    />
                  )}
                </button>
              ))}
            </nav>
          )}
        </header>

        {/* Vùng cuộn chính chứa nội dung tờ trình */}
        <div
          ref={scrollContainerRef}
          className="flex-1 min-h-0 overflow-y-auto px-12 sm:px-14 py-6 appraisal-print-root"
        >
          <div className="max-w-5xl mx-auto space-y-5">
            {actionError && (
              <div
                role="alert"
                className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700 appraisal-noprint"
              >
                {actionError}
              </div>
            )}

            {stages && activeStage && (
              <StagePanel
                key={activeStage.stage}
                stages={stages}
                stage={activeStage}
                stagePages={stageTabs}
                activePageId={activePageId}
                activePageFlaggedSectionIds={activePageFlaggedSectionIds}
                brief={effectiveBrief}
                readOnly={readOnly}
                onOpenPage={openPage}
                onOpenSection={openVerdictSection}
                onOpenTargetSection={openTargetSection}
                onOpenStage={openStage}
                onScrollToConclusion={handleScrollToConclusion}
                onGeneratePending={generatePending}
              />
            )}

            {body}
          </div>
        </div>
      </div>

      {historyOpen && activePageId && (
        <HistoryPanel workspaceId={workspaceId} pageId={activePageId} onClose={() => setHistoryOpen(false)} />
      )}

      {selection && <SelectionAskButton selection={selection} onAsk={handleAsk} />}
      {askSession && (
        <AskWidget
          key={askSession.id}
          workspaceId={workspaceId}
          context={askSession.context}
          initialThreadId={askSession.threadId}
          isOpen={isAskOpen}
          sidePanelOffset={isSidePanelOpen}
          onMinimize={() => setIsAskOpen(false)}
          onClose={() => {
            setIsAskOpen(false)
            setAskSession(null)
          }}
          onThreadCreated={(tid) =>
            setAskSession((prev) => (prev ? { ...prev, threadId: tid } : prev))
          }
          onOpenFullThread={handleOpenFullThread}
          onSelectCitation={handleSelectCitation}
          onInsertToReport={insertToReport}
        />
      )}
      {!isAskOpen && (
        <button
          type="button"
          onClick={handleOpenAskFab}
          title={askSession ? 'Mở lại cuộc hỏi nhanh' : 'Hỏi nhanh AI'}
          aria-label={askSession ? 'Mở lại cuộc hỏi nhanh' : 'Hỏi nhanh AI'}
          className={`print:hidden fixed bottom-5 z-40 inline-flex items-center gap-2 rounded-full bg-[#123A4D] text-white shadow-lg hover:bg-[#0E2F3F] active:scale-[0.98] transition-all cursor-pointer ${
            askSession ? 'pl-3.5 pr-4 py-2.5' : 'p-3.5'
          } ${
            isSidePanelOpen
              ? 'right-[calc(480px+1.25rem)] xl:right-[calc(600px+1.25rem)]'
              : 'right-5'
          }`}
        >
          <span className="relative inline-flex">
            <MessageSquare className="w-5 h-5" />
            {askSession && (
              <span
                className={`absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full ring-2 ring-[#123A4D] ${
                  isAskStreaming ? 'bg-amber-400 animate-pulse' : 'bg-emerald-400'
                }`}
              />
            )}
          </span>
          {askSession && (
            <span className="text-xs font-medium max-w-36 truncate">
              {isAskStreaming ? 'AI đang trả lời...' : 'Mở lại hỏi nhanh'}
            </span>
          )}
        </button>
      )}
      {regen && <RegenerateModal section={regen} submitting={submitting} error={modalError} onSubmit={submitRegenerate} onClose={() => setRegen(null)} />}
      {disabling && <DisableFieldModal field={disabling.field} generated={disabling.section.generation !== null} submitting={submitting} error={modalError} onSubmit={submitDisable} onClose={() => setDisabling(null)} />}
      {overriding && (
        <OverrideVerdictModal
          field={overriding.field}
          aiValue={overriding.field.cells[0]?.display ?? overriding.field.cells[0]?.value_text ?? null}
          submitting={submitting}
          error={modalError}
          onSubmit={(val, cmt) => void submitOverride(val, cmt)}
          onRevert={() => void revertOverride(overriding.section, overriding.field)}
          onClose={() => setOverriding(null)}
        />
      )}
      {isSidePanelOpen && (
        <WorkspaceSidePanel workspaceId={workspaceId} target={sidePanelTarget} onClose={() => { setIsSidePanelOpen(false); setSidePanelTarget(null) }} />
      )}
    </div>

    {printData && <AppraisalPrintDocument data={printData} />}
    </>
  )
}
