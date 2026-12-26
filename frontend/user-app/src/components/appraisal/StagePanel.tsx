import type { AppraisalFlowBrief, AppraisalPageSummary, AppraisalStage, AppraisalVerdictItem } from '@shared/index'
import { ArrowRight, ChevronDown, ChevronRight, Loader2, Lock, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { STAGE_STYLE, conclusionDecisionLabel, stageCaption, stageStatusLabel } from './appraisalUtils'

interface StagePanelProps {
  stages: AppraisalStage[]
  stage: AppraisalStage
  stagePages?: AppraisalPageSummary[]
  activePageId?: string
  activePageFlaggedSectionIds?: string[]
  brief?: AppraisalFlowBrief | null
  readOnly: boolean
  onOpenPage?: (pageId: string) => void
  onOpenSection: (item: AppraisalVerdictItem) => void
  onOpenTargetSection: (pageId: string, sectionId: string) => void
  onOpenStage: (stage: AppraisalStage) => void
  onScrollToConclusion: () => void
  onGeneratePending: () => Promise<void>
}

const SCREENING_CRITERIA_HINT: Record<string, string> = {
  'Đăng ký doanh nghiệp': 'Tư cách pháp lý & đối chiếu thông tin LOS',
  'Ngành nghề và chính sách': 'Đối chiếu lĩnh vực cấm, hạn chế cấp tín dụng',
  'Tổng hợp CIC': 'Lịch sử tín dụng & nhóm nợ tại các TCTD (nhóm 1–2 đạt)',
}

function itemLabel(item: AppraisalVerdictItem, stageNumber: number): string {
  if (item.result === null) return item.status === 'FAILED' ? 'Lỗi khi sinh' : 'Chưa xong'
  const base =
    stageNumber === 3 && item.result === 'NEEDS_SUPPLEMENT' ? 'Cần làm rõ' : STAGE_STYLE[item.result].label
  return item.overridden ? `${base} · Chuyên viên` : base
}

function itemStatusKey(item: AppraisalVerdictItem) {
  if (item.result === null) return 'PENDING' as const
  return item.result
}

/** Thanh tóm tắt trạng thái giai đoạn và 1 việc cần làm tiếp theo. */
export function StagePanel({
  stages,
  stage,
  stagePages,
  activePageId,
  activePageFlaggedSectionIds,
  brief,
  readOnly,
  onOpenPage,
  onOpenSection,
  onOpenTargetSection,
  onOpenStage,
  onScrollToConclusion,
  onGeneratePending,
}: StagePanelProps) {
  const [open, setOpen] = useState(stage.stage !== 3)
  const [busy, setBusy] = useState(false)

  if (stage.locked) {
    return (
      <div className="flex items-center gap-2.5 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600 shadow-[0_1px_2px_rgba(15,23,42,0.03)] appraisal-noprint">
        <Lock className="w-4 h-4 shrink-0 text-slate-400" />
        <span>Giai đoạn này đang khóa: {stageCaption(stages, stage).toLowerCase()}.</span>
      </div>
    )
  }

  const missing = stage.total - stage.done - stage.generating - stage.failed
  const canGenerate = !readOnly && missing > 0 && stage.generating === 0
  const generate = async () => {
    setBusy(true)
    try {
      await onGeneratePending()
    } finally {
      setBusy(false)
    }
  }

  const flagged = stage.items.filter((i) => i.result !== null && i.result !== 'PASS')
  const nextStage = stages.find((s) => s.stage === stage.stage + 1 && !s.locked && s.page_ids.length > 0)

  const isDetailStage = stage.stage === 3 && stage.items.length === 0
  const activeTabIndex = isDetailStage && stagePages && activePageId
    ? stagePages.findIndex((p) => p.page_id === activePageId)
    : -1
  const activeTab = activeTabIndex >= 0 && stagePages ? stagePages[activeTabIndex] : undefined
  const activeFlaggedIds = isDetailStage ? (activePageFlaggedSectionIds ?? []) : []
  const otherFlaggedTab = isDetailStage && stagePages
    ? stagePages.find((p) => p.page_id !== activePageId && p.has_labels)
    : undefined
  const nextTabInStage =
    isDetailStage && stagePages && activeTabIndex >= 0 && activeTabIndex < stagePages.length - 1
      ? stagePages[activeTabIndex + 1]
      : undefined

  // Xác định 1 hành động tiếp theo duy nhất theo tình trạng giai đoạn
  let nextText: string | null = null
  let nextAction: React.ReactNode = null

  if (stage.generating > 0) {
    nextText = `AI đang chuẩn bị, xong ${stage.done}/${stage.total} mục. Bạn có thể đọc trước mục đã xong.`
  } else if (canGenerate) {
    nextText = `Còn ${missing} mục chưa có nội dung`
    nextAction = (
      <button
        type="button"
        onClick={() => void generate()}
        disabled={busy}
        className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg bg-[#1B475D] px-3 py-1.5 text-xs font-medium text-white shadow-xs hover:bg-[#143648] disabled:opacity-50 transition-colors cursor-pointer"
      >
        {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
        Sinh {missing} mục còn thiếu
      </button>
    )
  } else if (flagged.length > 0) {
    const firstFlagged = flagged[0]
    nextText = `Đang vướng: ${firstFlagged.title}`
    nextAction = (
      <button
        type="button"
        onClick={() => onOpenSection(firstFlagged)}
        className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1 text-xs font-medium text-[#123A4D] hover:text-[#0B2532] hover:underline underline-offset-2 transition-colors cursor-pointer"
      >
        Xem mục này
        <ArrowRight className="w-3.5 h-3.5" />
      </button>
    )
  } else if (isDetailStage && activeFlaggedIds.length > 0 && activePageId) {
    const firstFlaggedId = activeFlaggedIds[0]
    nextText = null
    nextAction = (
      <button
        type="button"
        onClick={() => onOpenTargetSection(activePageId, firstFlaggedId)}
        className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-100/80 transition-colors cursor-pointer"
      >
        Xem mục cần lưu ý
        <ArrowRight className="w-3.5 h-3.5" />
      </button>
    )
  } else if (isDetailStage && otherFlaggedTab && onOpenPage) {
    nextText = null
    nextAction = (
      <button
        type="button"
        onClick={() => onOpenPage(otherFlaggedTab.page_id)}
        className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-100/80 transition-colors cursor-pointer"
      >
        Kiểm tra &ldquo;{otherFlaggedTab.title}&rdquo;
        <ArrowRight className="w-3.5 h-3.5" />
      </button>
    )
  } else if (isDetailStage && nextTabInStage && onOpenPage) {
    nextText = null
    nextAction = (
      <button
        type="button"
        onClick={() => onOpenPage(nextTabInStage.page_id)}
        className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-[#123A4D] shadow-2xs hover:bg-slate-50 transition-colors cursor-pointer"
      >
        Tiếp: {nextTabInStage.title}
        <ArrowRight className="w-3.5 h-3.5" />
      </button>
    )
  } else if (stage.status === 'PASS' && nextStage) {
    nextText = 'Đã sẵn sàng cho bước tiếp theo'
    nextAction = (
      <button
        type="button"
        onClick={() => onOpenStage(nextStage)}
        className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg bg-[#1B475D] px-3 py-1.5 text-xs font-medium text-white shadow-xs hover:bg-[#143648] transition-colors cursor-pointer"
      >
        Sang &ldquo;{nextStage.label}&rdquo;
        <ArrowRight className="w-3.5 h-3.5" />
      </button>
    )
  } else if (stage.stage === 4 && stage.status === 'PASS') {
    if (brief?.has_conclusion) {
      const decLabel = conclusionDecisionLabel(brief.conclusion_decision)
      nextText = decLabel ? `Đã kết luận: ${decLabel}` : 'Đã có kết luận của chuyên viên'
      nextAction = (
        <button
          type="button"
          onClick={onScrollToConclusion}
          className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-[#123A4D] shadow-2xs hover:bg-slate-50 transition-colors cursor-pointer"
        >
          Xem kết luận
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      )
    } else if (brief?.assessment_page_id && brief?.assessment_section_id) {
      const targetPageId = brief.assessment_page_id
      const targetSectionId = brief.assessment_section_id
      nextText = 'Chờ kết luận chuyên viên'
      nextAction = (
        <button
          type="button"
          onClick={() => onOpenTargetSection(targetPageId, targetSectionId)}
          className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg brand-gradient px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs hover:opacity-95 transition-opacity cursor-pointer"
        >
          Chốt kết luận
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      )
    }
  }

  if (stage.items.length === 0) {
    if (!nextText && !nextAction) return null
    const headerTitle = isDetailStage && activeTab ? activeTab.title : stage.label
    const showClarificationPill =
      stage.stage === 4 &&
      stage.status === 'PASS' &&
      !brief?.has_conclusion &&
      (brief?.clarification_count ?? 0) > 0
    const dotClass =
      isDetailStage && activeFlaggedIds.length > 0
        ? 'bg-amber-400 border-amber-400'
        : stage.stage === 4 && stage.status === 'PASS' && !brief?.has_conclusion
          ? 'bg-[#1B475D] border-[#1B475D]'
          : STAGE_STYLE[stage.status].dot
    const accentBorder =
      (isDetailStage && activeFlaggedIds.length > 0) || showClarificationPill
        ? 'border-l-amber-400'
        : stage.status === 'FAIL'
          ? 'border-l-red-500'
          : stage.status === 'PASS' && (stage.stage !== 4 || brief?.has_conclusion)
            ? 'border-l-emerald-500'
            : 'border-l-[#1B475D]'
    return (
      <div
        className={`flex flex-wrap items-center gap-2.5 rounded-xl border border-slate-200/90 border-l-[3px] ${accentBorder} bg-white px-4 py-2.5 text-sm text-slate-600 shadow-[0_2px_6px_rgba(15,23,42,0.04)] appraisal-noprint`}
      >
        <span className="inline-flex items-center gap-2 font-semibold text-[#0F2D3B] shrink-0">
          {stage.generating > 0 ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin text-sky-600" />
          ) : (
            <span className={`h-2 w-2 rounded-full ${dotClass}`} />
          )}
          <span>{headerTitle}</span>
        </span>
        {isDetailStage && activeFlaggedIds.length > 0 && (
          <span className="inline-flex items-center rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 whitespace-nowrap">
            {activeFlaggedIds.length} mục cần lưu ý
          </span>
        )}
        {nextText && (
          <>
            <span className="text-slate-300">|</span>
            <span className="text-xs font-medium text-slate-600">{nextText}</span>
          </>
        )}
        {showClarificationPill && brief && (
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 whitespace-nowrap">
            <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
            {brief.clarification_count} điểm cần làm rõ
          </span>
        )}
        {nextAction}
      </div>
    )
  }

  const style = STAGE_STYLE[stage.status]
  const passedCount = stage.items.filter((i) => i.result === 'PASS').length
  const statusTextClass =
    stage.status === 'PASS'
      ? 'text-emerald-700'
      : stage.status === 'FAIL'
        ? 'text-rose-700'
        : stage.status === 'NEEDS_SUPPLEMENT'
          ? 'text-amber-800'
          : 'text-slate-600'
  const listAccentBorder =
    stage.status === 'PASS'
      ? 'border-l-emerald-500'
      : stage.status === 'FAIL'
        ? 'border-l-red-500'
        : stage.status === 'NEEDS_SUPPLEMENT'
          ? 'border-l-amber-400'
          : 'border-l-slate-300'

  return (
    <div
      className={`rounded-xl border border-slate-200/90 border-l-[3px] ${listAccentBorder} bg-white px-4 py-2.5 text-sm text-slate-700 shadow-[0_2px_6px_rgba(15,23,42,0.04)] appraisal-noprint`}
    >
      <div className="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          className="flex min-w-0 items-center gap-2 text-left cursor-pointer group"
          aria-expanded={open}
          title={
            stage.stage === 3
              ? open
                ? 'Thu gọn danh sách hạng mục'
                : 'Xem danh sách hạng mục'
              : open
                ? 'Thu gọn danh sách tiêu chí sàng lọc'
                : 'Xem danh sách tiêu chí sàng lọc'
          }
        >
          {open ? (
            <ChevronDown className="w-4 h-4 shrink-0 text-slate-400 group-hover:text-slate-600 transition-colors" />
          ) : (
            <ChevronRight className="w-4 h-4 shrink-0 text-slate-400 group-hover:text-slate-600 transition-colors" />
          )}
          <span className={`inline-flex items-center gap-1.5 text-xs font-semibold whitespace-nowrap ${statusTextClass}`}>
            <span className={`h-2 w-2 shrink-0 rounded-full ${style.dot}`} />
            {stage.status === 'PENDING'
              ? stageCaption(stages, stage)
              : stage.stage === 3
                ? stageStatusLabel(stage)
                : `Sàng lọc: ${stageStatusLabel(stage)}`}
          </span>
          <span className="text-xs text-slate-500 tabular-nums whitespace-nowrap">
            · {stage.stage === 3 ? `${passedCount}/${stage.items.length} hạng mục đạt` : `${passedCount}/${stage.items.length} tiêu chí`}
          </span>
          {nextText && <span className="truncate text-xs text-slate-500">· {nextText}</span>}
        </button>
        {nextAction}
      </div>
      {open && (
        <div className="mt-2.5 space-y-1 border-t border-slate-100 pt-2">
          {stage.items.map((item) => {
            const key = itemStatusKey(item)
            const itemStyle = STAGE_STYLE[key]
            const hint = SCREENING_CRITERIA_HINT[item.title.trim()]
            return (
              <button
                key={item.section_id}
                type="button"
                onClick={() => onOpenSection(item)}
                className="flex w-full items-center justify-between gap-3 rounded-lg px-2.5 py-1.5 text-left hover:bg-slate-50 transition-colors cursor-pointer group"
              >
                <span className="flex min-w-0 items-center gap-2">
                  <span className={`h-2 w-2 shrink-0 rounded-full ${itemStyle.dot}`} />
                  <span className="text-xs font-medium text-slate-800 whitespace-nowrap">{item.title}</span>
                  {hint && <span className="truncate text-xs text-slate-500">— {hint}</span>}
                </span>
                <span className="flex shrink-0 items-center gap-1.5">
                  <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${itemStyle.badge}`}>
                    {itemLabel(item, stage.stage)}
                  </span>
                  <ArrowRight className="w-3.5 h-3.5 text-slate-300 group-hover:text-slate-500 transition-colors" />
                </span>
              </button>
            )
          })}
          {stage.stage < 3 && stage.status !== 'PASS' && stage.status !== 'PENDING' && !readOnly && (
            <p className="px-2.5 pt-1 text-xs text-slate-500 leading-relaxed">
              Các giai đoạn sau mở khi kết luận đạt. Bổ sung tài liệu rồi bấm &ldquo;Sinh lại&rdquo; ở mục tương ứng; nếu AI kết luận
              sai, vô hiệu hóa ô &ldquo;Kết luận sàng lọc&rdquo; (hoặc nhóm nợ CIC) kèm lý do.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
