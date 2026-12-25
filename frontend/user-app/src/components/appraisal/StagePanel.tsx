import type { AppraisalFlowBrief, AppraisalStage, AppraisalVerdictItem } from '@shared/index'
import { ArrowRight, ChevronDown, ChevronRight, Loader2, Lock, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { STAGE_STYLE, stageCaption } from './appraisalUtils'

interface StagePanelProps {
  stages: AppraisalStage[]
  stage: AppraisalStage
  brief?: AppraisalFlowBrief | null
  readOnly: boolean
  onOpenSection: (item: AppraisalVerdictItem) => void
  onOpenTargetSection: (pageId: string, sectionId: string) => void
  onOpenStage: (stage: AppraisalStage) => void
  onScrollToConclusion: () => void
  onGeneratePending: () => Promise<void>
}

function itemLabel(item: AppraisalVerdictItem): string {
  if (item.result === null) return item.status === 'FAILED' ? 'Lỗi khi sinh' : 'Chưa xong'
  if (item.overridden) return 'Chuyên viên bỏ kết luận AI'
  return STAGE_STYLE[item.result].label
}

/** Thanh tóm tắt trạng thái giai đoạn và 1 việc cần làm tiếp theo. */
export function StagePanel({
  stages,
  stage,
  brief,
  readOnly,
  onOpenSection,
  onOpenTargetSection,
  onOpenStage,
  onScrollToConclusion,
  onGeneratePending,
}: StagePanelProps) {
  const [open, setOpen] = useState(false)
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

  const flagged = stage.items.filter((i) => i.result !== null && i.result !== 'PASS' && !i.overridden)
  const nextStage = stages.find((s) => s.stage === stage.stage + 1 && !s.locked && s.page_ids.length > 0)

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
        className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg bg-[#123A4D] px-3 py-1.5 text-xs font-medium text-white shadow-2xs hover:bg-[#0D2B3A] disabled:opacity-50 transition-colors cursor-pointer"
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
        className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg border border-current/20 bg-white/80 px-3 py-1.5 text-xs font-medium hover:bg-white transition-colors cursor-pointer"
      >
        Xem mục này
        <ArrowRight className="w-3.5 h-3.5" />
      </button>
    )
  } else if (stage.status === 'PASS' && nextStage) {
    nextText = 'Đã sẵn sàng cho bước tiếp theo'
    nextAction = (
      <button
        type="button"
        onClick={() => onOpenStage(nextStage)}
        className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg bg-[#123A4D] px-3 py-1.5 text-xs font-medium text-white shadow-2xs hover:bg-[#0D2B3A] transition-colors cursor-pointer"
      >
        Sang &ldquo;{nextStage.label}&rdquo;
        <ArrowRight className="w-3.5 h-3.5" />
      </button>
    )
  } else if (stage.stage === 4 && stage.status === 'PASS') {
    if (brief?.has_conclusion) {
      nextText = 'Đã có kết luận của chuyên viên'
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
    } else if (brief && brief.clarification_count > 0 && brief.clarification_page_id && brief.clarification_section_id) {
      const targetPageId = brief.clarification_page_id
      const targetSectionId = brief.clarification_section_id
      nextText = `Có ${brief.clarification_count} điểm cần làm rõ trước khi kết luận`
      nextAction = (
        <button
          type="button"
          onClick={() => onOpenTargetSection(targetPageId, targetSectionId)}
          className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg bg-[#123A4D] px-3 py-1.5 text-xs font-medium text-white shadow-2xs hover:bg-[#0D2B3A] transition-colors cursor-pointer"
        >
          Xem điểm đầu tiên
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      )
    } else if (brief?.assessment_page_id && brief?.assessment_section_id) {
      const targetPageId = brief.assessment_page_id
      const targetSectionId = brief.assessment_section_id
      nextText = 'Đã hoàn thành phân tích, sẵn sàng viết kết luận'
      nextAction = (
        <button
          type="button"
          onClick={() => onOpenTargetSection(targetPageId, targetSectionId)}
          className="ml-auto shrink-0 whitespace-nowrap inline-flex items-center gap-1.5 rounded-lg bg-[#123A4D] px-3 py-1.5 text-xs font-medium text-white shadow-2xs hover:bg-[#0D2B3A] transition-colors cursor-pointer"
        >
          Đi tới Đánh giá tổng hợp
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      )
    }
  }

  if (stage.items.length === 0) {
    if (!nextText && !nextAction) return null
    return (
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200/90 bg-white px-4 py-2.5 text-sm text-slate-600 shadow-[0_1px_2px_rgba(15,23,42,0.03)] appraisal-noprint">
        <span className="inline-flex items-center gap-2 font-medium text-slate-700 shrink-0">
          {stage.generating > 0 ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin text-sky-600" />
          ) : (
            <span className={`h-2 w-2 rounded-full ${STAGE_STYLE[stage.status].dot}`} />
          )}
          <span>{stage.label}</span>
        </span>
        {nextText && (
          <>
            <span className="text-slate-300">|</span>
            <span className="text-xs text-slate-600">{nextText}</span>
          </>
        )}
        {nextAction}
      </div>
    )
  }

  const style = STAGE_STYLE[stage.status]
  return (
    <div className={`rounded-xl border px-4 py-2.5 text-sm shadow-[0_1px_2px_rgba(15,23,42,0.03)] appraisal-noprint ${style.panel}`}>
      <div className="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          className="flex min-w-0 items-center gap-2 text-left cursor-pointer"
          aria-expanded={open}
        >
          {open ? <ChevronDown className="w-4 h-4 shrink-0" /> : <ChevronRight className="w-4 h-4 shrink-0" />}
          <span className={`h-2.5 w-2.5 shrink-0 rounded-full border-2 ${style.dot}`} />
          <span className="font-semibold whitespace-nowrap">
            {stage.status === 'PENDING' ? stageCaption(stages, stage) : `Sàng lọc: ${style.label}`}
          </span>
          {nextText && <span className="truncate text-xs opacity-85">· {nextText}</span>}
        </button>
        {nextAction}
      </div>
      {open && (
        <div className="mt-2.5 space-y-1 pl-6 border-t border-current/10 pt-2">
          {stage.items.map((item) => (
            <button
              key={item.section_id}
              type="button"
              onClick={() => onOpenSection(item)}
              className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs hover:bg-white/70 transition-colors cursor-pointer"
            >
              <span className={`h-2 w-2 shrink-0 rounded-full ${item.result ? STAGE_STYLE[item.overridden ? 'PASS' : item.result].dot : STAGE_STYLE.PENDING.dot}`} />
              <span className="font-medium">{item.title}</span>
              <span className="opacity-75">{itemLabel(item)}</span>
            </button>
          ))}
          {stage.status !== 'PASS' && stage.status !== 'PENDING' && !readOnly && (
            <p className="pt-1 text-xs opacity-80 leading-relaxed">
              Các giai đoạn sau mở khi kết luận đạt. Bổ sung tài liệu rồi bấm &ldquo;Sinh lại&rdquo; ở mục tương ứng; nếu AI kết luận
              sai, vô hiệu hóa ô &ldquo;Kết luận sàng lọc&rdquo; (hoặc nhóm nợ CIC) kèm lý do.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
