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

const SCREENING_CRITERIA_HINT: Record<string, string> = {
  'Đăng ký doanh nghiệp': 'Tư cách pháp lý & đối chiếu thông tin LOS',
  'Ngành nghề và chính sách': 'Đối chiếu lĩnh vực cấm, hạn chế cấp tín dụng',
  'Tổng hợp CIC': 'Lịch sử tín dụng & nhóm nợ tại các TCTD (nhóm 1–2 đạt)',
}

function itemLabel(item: AppraisalVerdictItem): string {
  if (item.result === null) return item.status === 'FAILED' ? 'Lỗi khi sinh' : 'Chưa xong'
  if (item.overridden) return 'Chuyên viên bỏ kết luận AI'
  return STAGE_STYLE[item.result].label
}

function itemStatusKey(item: AppraisalVerdictItem) {
  if (item.result === null) return 'PENDING' as const
  if (item.overridden) return 'PASS' as const
  return item.result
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
  const [open, setOpen] = useState(true)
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
  const passedCount = stage.items.filter((i) => i.overridden || i.result === 'PASS').length

  return (
    <div className="rounded-xl border border-slate-200/90 bg-white px-4 py-2.5 text-sm text-slate-700 shadow-[0_1px_2px_rgba(15,23,42,0.03)] appraisal-noprint">
      <div className="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          className="flex min-w-0 items-center gap-2 text-left cursor-pointer group"
          aria-expanded={open}
          title={open ? 'Thu gọn danh sách tiêu chí sàng lọc' : 'Xem danh sách tiêu chí sàng lọc'}
        >
          {open ? (
            <ChevronDown className="w-4 h-4 shrink-0 text-slate-400 group-hover:text-slate-600 transition-colors" />
          ) : (
            <ChevronRight className="w-4 h-4 shrink-0 text-slate-400 group-hover:text-slate-600 transition-colors" />
          )}
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${style.badge}`}
          >
            <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${style.dot}`} />
            {stage.status === 'PENDING' ? stageCaption(stages, stage) : `Sàng lọc: ${style.label}`}
          </span>
          <span className="text-xs font-medium text-slate-500 tabular-nums whitespace-nowrap">
            {passedCount}/{stage.items.length} tiêu chí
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
                    {itemLabel(item)}
                  </span>
                  <ArrowRight className="w-3.5 h-3.5 text-slate-300 group-hover:text-slate-500 transition-colors" />
                </span>
              </button>
            )
          })}
          {stage.status !== 'PASS' && stage.status !== 'PENDING' && !readOnly && (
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
