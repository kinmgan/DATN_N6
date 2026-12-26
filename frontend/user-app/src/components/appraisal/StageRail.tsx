import type { AppraisalFlowBrief, AppraisalStage } from '@shared/index'
import { ArrowLeft, Check, Loader2, Lock, PanelLeftOpen, Printer } from 'lucide-react'
import { Link } from 'react-router'
import { stageCaption } from './appraisalUtils'

interface StageRailProps {
  workspaceId: string
  stages: AppraisalStage[]
  activeStage: number
  brief?: AppraisalFlowBrief | null
  isSidebarOpen: boolean
  onOpenSidebar: () => void
  onOpenStage: (stage: AppraisalStage) => void
  onPrint: () => void
  isPrinting?: boolean
}

function isStageComplete(stage: AppraisalStage, brief?: AppraisalFlowBrief | null): boolean {
  if (stage.stage === 4) {
    return stage.status === 'PASS' && Boolean(brief?.has_conclusion)
  }
  return stage.status === 'PASS'
}

function stepBadgeStyle(stage: AppraisalStage, active: boolean, brief?: AppraisalFlowBrief | null) {
  if (stage.locked) {
    return 'border-slate-200 bg-slate-100 text-slate-400'
  }
  if (isStageComplete(stage, brief)) {
    return active
      ? 'border-emerald-600 bg-emerald-600 text-white ring-4 ring-emerald-500/20 shadow-xs'
      : 'border-emerald-500 bg-emerald-500 text-white shadow-2xs'
  }
  if (stage.status === 'FAIL') {
    return active
      ? 'border-red-600 bg-red-600 text-white ring-4 ring-red-500/20 shadow-xs'
      : 'border-red-500 bg-red-100 text-red-700'
  }
  if (stage.status === 'NEEDS_SUPPLEMENT') {
    return active
      ? 'border-amber-500 bg-amber-500 text-white ring-4 ring-amber-500/20 shadow-xs'
      : 'border-amber-400 bg-amber-100 text-amber-800'
  }
  return active
    ? 'border-[#1B475D] bg-[#1B475D] text-white ring-4 ring-[#1B475D]/15 shadow-xs'
    : 'border-slate-300 bg-white text-slate-700'
}

function stepCaptionColor(stage: AppraisalStage, active: boolean, brief?: AppraisalFlowBrief | null): string {
  if (stage.locked) return 'text-slate-400'
  if (isStageComplete(stage, brief)) return 'text-emerald-700 font-medium'
  if (stage.status === 'FAIL') return 'text-red-700 font-medium'
  if (stage.status === 'NEEDS_SUPPLEMENT') return 'text-amber-700 font-medium'
  return active ? 'text-[#1B475D] font-medium' : 'text-slate-500'
}

function connectorColor(stage: AppraisalStage, brief?: AppraisalFlowBrief | null): string {
  if (stage.locked) return 'bg-slate-200'
  if (isStageComplete(stage, brief)) return 'bg-emerald-400'
  if (stage.status === 'FAIL') return 'bg-red-300'
  if (stage.status === 'NEEDS_SUPPLEMENT') return 'bg-amber-300'
  return 'bg-slate-200'
}

/** Thanh tiến trình dọc toàn chiều cao màn hình cho 4 giai đoạn thẩm định. */
export function StageRail({
  workspaceId,
  stages,
  activeStage,
  brief,
  isSidebarOpen,
  onOpenSidebar,
  onOpenStage,
  onPrint,
  isPrinting = false,
}: StageRailProps) {
  const hasUnlockedStage = stages.some((s) => !s.locked)
  const doneStages = stages.filter((s) => isStageComplete(s, brief)).length
  const progressPct = stages.length > 0 ? Math.round((doneStages / stages.length) * 100) : 0

  return (
    <aside
      aria-label="Các giai đoạn thẩm định"
      className="appraisal-noprint hidden md:flex w-[272px] shrink-0 h-full flex-col bg-white border-r border-slate-200/90"
    >
      {/* Đầu thanh: nút mở sidebar + quay lại hồ sơ */}
      <div className="h-[64px] px-4 border-b border-slate-200/80 flex items-center justify-between gap-2 shrink-0">
        <Link
          to={`/workspaces/${encodeURIComponent(workspaceId)}`}
          onClick={onOpenSidebar}
          className="inline-flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100 hover:text-slate-950 transition-colors"
        >
          <ArrowLeft className="w-4 h-4 text-slate-500" />
          <span>Quay lại hồ sơ</span>
        </Link>

        {!isSidebarOpen && (
          <button
            type="button"
            onClick={onOpenSidebar}
            title="Mở danh sách hồ sơ"
            aria-label="Mở danh sách hồ sơ"
            className="p-1.5 rounded-lg border border-slate-200 bg-white text-slate-500 hover:text-slate-900 hover:bg-slate-50 transition-colors cursor-pointer"
          >
            <PanelLeftOpen className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Tiêu đề nhỏ + tiến độ tổng + thanh progress bar */}
      <div className="px-5 pt-5 pb-3 shrink-0 space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
            Quy trình thẩm định
          </span>
          <span
            className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold tabular-nums ${
              doneStages === stages.length && stages.length > 0
                ? 'bg-emerald-100 text-emerald-800'
                : doneStages > 0
                  ? 'bg-[#E6F1F5] text-[#1B475D]'
                  : 'bg-slate-100 text-slate-600'
            }`}
          >
            {doneStages}/{stages.length}
          </span>
        </div>
        <div
          className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden"
          role="progressbar"
          aria-valuenow={progressPct}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Tiến độ hoàn thành quy trình thẩm định"
        >
          <div
            className="h-full rounded-full transition-all duration-500"
            style={{
              width: `${progressPct}%`,
              backgroundImage:
                doneStages === stages.length && stages.length > 0
                  ? 'linear-gradient(90deg, #10b981 0%, #059669 100%)'
                  : 'linear-gradient(90deg, #1b475d 0%, #2c7a7b 60%, #10b981 100%)',
            }}
          />
        </div>
      </div>

      {/* 4 giai đoạn trải dọc với đoạn nối tô màu theo trạng thái */}
      <nav className="flex-1 min-h-0 px-3.5 py-2 flex flex-col">
        <ol className="relative flex-1 flex flex-col">
          {stages.map((s, idx) => {
            const active = s.stage === activeStage
            const clickable = !s.locked && s.page_ids.length > 0
            const isLast = idx === stages.length - 1
            return (
              <li key={s.stage} className={`relative flex flex-col ${isLast ? '' : 'flex-1'}`}>
                {/* Đoạn nối dọc xuống bước tiếp theo */}
                {!isLast && (
                  <span
                    aria-hidden
                    className={`pointer-events-none absolute left-[25px] top-10 bottom-0 w-[2px] rounded-full transition-colors ${connectorColor(s, brief)}`}
                  />
                )}

                <button
                  type="button"
                  disabled={!clickable}
                  onClick={() => onOpenStage(s)}
                  aria-current={active ? 'step' : undefined}
                  title={s.locked ? stageCaption(stages, s, brief) : undefined}
                  className={`relative w-full flex items-start gap-3.5 rounded-xl px-3 py-3 text-left transition-all ${
                    active
                      ? 'bg-[#EBF4F7] ring-1 ring-[#1B475D]/25 border-l-[3px] border-l-[#1B475D] shadow-[0_1px_3px_rgba(27,71,93,0.08)]'
                      : clickable
                        ? 'hover:bg-slate-50 cursor-pointer'
                        : 'opacity-70 cursor-not-allowed'
                  }`}
                >
                  <span
                    className={`relative z-10 mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border text-xs font-semibold tabular-nums transition-all ${stepBadgeStyle(s, active, brief)}`}
                  >
                    {s.locked ? (
                      <Lock className="w-3.5 h-3.5" />
                    ) : s.generating > 0 ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : isStageComplete(s, brief) ? (
                      <Check className="w-3.5 h-3.5 stroke-[2.75]" />
                    ) : (
                      s.stage
                    )}
                  </span>

                  <span className="min-w-0 flex-1 pt-0.5">
                    <span
                      className={`block text-[13.5px] leading-snug ${
                        active
                          ? 'font-semibold text-[#0F2D3B]'
                          : s.locked
                            ? 'font-medium text-slate-400'
                            : 'font-semibold text-slate-800'
                      }`}
                    >
                      {s.label}
                    </span>
                    <span
                      className={`mt-1 block text-xs leading-relaxed ${stepCaptionColor(s, active, brief)}`}
                    >
                      {stageCaption(stages, s, brief)}
                    </span>
                  </span>
                </button>
              </li>
            )
          })}
        </ol>
      </nav>

      {/* Chân thanh: nút In toàn bộ nội dung thẩm định */}
      {stages.length > 0 && (
        <div className="p-4 border-t border-slate-200/80 bg-slate-50/50 shrink-0">
          <button
            type="button"
            onClick={onPrint}
            disabled={!hasUnlockedStage || isPrinting}
            title={!hasUnlockedStage ? 'Chưa có giai đoạn nào mở để in' : 'In toàn bộ nội dung thẩm định'}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-xs font-semibold text-slate-700 shadow-2xs hover:bg-slate-50 hover:text-slate-950 disabled:opacity-50 disabled:bg-slate-50 disabled:cursor-not-allowed transition-colors cursor-pointer"
          >
            {isPrinting ? (
              <Loader2 className="w-4 h-4 text-slate-500 animate-spin" />
            ) : (
              <Printer className="w-4 h-4 text-slate-500" />
            )}
            <span>{isPrinting ? 'Đang chuẩn bị in...' : 'In'}</span>
          </button>
        </div>
      )}
    </aside>
  )
}
