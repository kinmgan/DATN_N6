import type { AppraisalStage, AppraisalVerdictItem } from '@shared/index'
import { ChevronDown, ChevronRight, Loader2, Lock, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { STAGE_STYLE, stageCaption } from './appraisalUtils'

interface StagePanelProps {
  stages: AppraisalStage[]
  stage: AppraisalStage
  readOnly: boolean
  onOpenSection: (item: AppraisalVerdictItem) => void
  onGeneratePending: () => Promise<void>
}

function itemLabel(item: AppraisalVerdictItem): string {
  if (item.result === null) return item.status === 'FAILED' ? 'Lỗi khi sinh' : 'Chưa xong'
  if (item.overridden) return 'Chuyên viên bỏ kết luận AI'
  return STAGE_STYLE[item.result].label
}

/** Thanh tóm tắt trạng thái giai đoạn và nút sinh mục còn thiếu. */
export function StagePanel({ stages, stage, readOnly, onOpenSection, onGeneratePending }: StagePanelProps) {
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
  const generateButton = canGenerate && (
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

  if (stage.items.length === 0) {
    if (!generateButton) return null
    return (
      <div className="flex items-center gap-3 rounded-xl border border-slate-200/90 bg-white px-4 py-2.5 text-sm text-slate-600 shadow-[0_1px_2px_rgba(15,23,42,0.03)] appraisal-noprint">
        <span className="inline-flex items-center gap-2 font-medium text-slate-700">
          <span className={`h-2 w-2 rounded-full ${STAGE_STYLE[stage.status].dot}`} />
          <span>{stage.label}</span>
        </span>
        <span className="text-slate-300">|</span>
        <span className="text-xs text-slate-500 tabular-nums">{stageCaption(stages, stage)}</span>
        {generateButton}
      </div>
    )
  }

  const style = STAGE_STYLE[stage.status]
  const flagged = stage.items.filter((i) => i.result !== null && i.result !== 'PASS' && !i.overridden)
  return (
    <div className={`rounded-xl border px-4 py-2.5 text-sm shadow-[0_1px_2px_rgba(15,23,42,0.03)] appraisal-noprint ${style.panel}`}>
      <div className="flex items-center gap-2.5">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          className="flex min-w-0 items-center gap-2 text-left cursor-pointer"
          aria-expanded={open}
        >
          {open ? <ChevronDown className="w-4 h-4 shrink-0" /> : <ChevronRight className="w-4 h-4 shrink-0" />}
          <span className={`h-2.5 w-2.5 shrink-0 rounded-full border-2 ${style.dot}`} />
          <span className="font-semibold whitespace-nowrap">
            {stage.status === 'PENDING' ? stageCaption(stages, stage) : `Kết luận: ${style.label}`}
          </span>
          {flagged.length > 0 && <span className="truncate text-xs opacity-85">· {flagged.map((i) => i.title).join(', ')}</span>}
        </button>
        {generateButton}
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
