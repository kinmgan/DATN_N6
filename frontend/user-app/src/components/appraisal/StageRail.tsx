import type { AppraisalStage } from '@shared/index'
import { ArrowLeft, Check, Loader2, Lock, PanelLeftOpen, Printer } from 'lucide-react'
import { Link } from 'react-router'
import { stageCaption } from './appraisalUtils'

interface StageRailProps {
  workspaceId: string
  stages: AppraisalStage[]
  activeStage: number
  isSidebarOpen: boolean
  onOpenSidebar: () => void
  onOpenStage: (stage: AppraisalStage) => void
  onPrint: () => void
  isPrinting?: boolean
}

function stepBadgeStyle(stage: AppraisalStage, active: boolean) {
  if (stage.locked) {
    return 'border-slate-200 bg-slate-50 text-slate-400'
  }
  if (stage.status === 'PASS') {
    return active
      ? 'border-emerald-600 bg-emerald-600 text-white ring-4 ring-emerald-600/15'
      : 'border-emerald-600 bg-emerald-50 text-emerald-700'
  }
  if (stage.status === 'FAIL') {
    return active
      ? 'border-red-600 bg-red-600 text-white ring-4 ring-red-600/15'
      : 'border-red-300 bg-red-50 text-red-700'
  }
  if (stage.status === 'NEEDS_SUPPLEMENT') {
    return active
      ? 'border-amber-500 bg-amber-500 text-white ring-4 ring-amber-500/15'
      : 'border-amber-300 bg-amber-50 text-amber-700'
  }
  return active
    ? 'border-[#123A4D] bg-[#123A4D] text-white ring-4 ring-[#123A4D]/15'
    : 'border-slate-300 bg-white text-slate-700'
}

/** Thanh tiến trình dọc toàn chiều cao màn hình cho 4 giai đoạn thẩm định. */
export function StageRail({
  workspaceId,
  stages,
  activeStage,
  isSidebarOpen,
  onOpenSidebar,
  onOpenStage,
  onPrint,
  isPrinting = false,
}: StageRailProps) {
  const hasUnlockedStage = stages.some((s) => !s.locked)
  const doneStages = stages.filter((s) => s.status === 'PASS').length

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

      {/* Tiêu đề nhỏ + tiến độ tổng */}
      <div className="px-5 pt-5 pb-2 flex items-center justify-between shrink-0">
        <span className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
          Quy trình thẩm định
        </span>
        <span className="text-xs font-medium tabular-nums text-slate-500">
          {doneStages}/{stages.length}
        </span>
      </div>

      {/* 4 giai đoạn trải dọc chạm gần hết chiều cao màn hình */}
      <nav className="flex-1 min-h-0 px-3.5 py-4 flex flex-col">
        <ol className="relative flex-1 flex flex-col justify-between">
          {/* Trục dọc nối liền giữa 4 giai đoạn */}
          <span
            aria-hidden
            className="pointer-events-none absolute left-[25px] top-7 bottom-7 w-px bg-slate-200"
          />

          {stages.map((s) => {
            const active = s.stage === activeStage
            const clickable = !s.locked && s.page_ids.length > 0
            return (
              <li key={s.stage} className="relative flex-1 flex items-center first:items-start last:items-end">
                <button
                  type="button"
                  disabled={!clickable}
                  onClick={() => onOpenStage(s)}
                  aria-current={active ? 'step' : undefined}
                  title={s.locked ? stageCaption(stages, s) : undefined}
                  className={`relative w-full flex items-start gap-3.5 rounded-xl px-3 py-3 text-left transition-all ${
                    active
                      ? 'bg-[#F0F6F9] ring-1 ring-[#123A4D]/20 shadow-[0_1px_2px_rgba(18,58,77,0.06)]'
                      : clickable
                        ? 'hover:bg-slate-50 cursor-pointer'
                        : 'opacity-75 cursor-not-allowed'
                  }`}
                >
                  <span
                    className={`relative z-10 mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border text-xs font-semibold tabular-nums transition-colors ${stepBadgeStyle(s, active)}`}
                  >
                    {s.locked ? (
                      <Lock className="w-3.5 h-3.5" />
                    ) : s.generating > 0 ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : s.status === 'PASS' ? (
                      <Check className="w-3.5 h-3.5 stroke-[2.5]" />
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
                            : 'font-medium text-slate-800'
                      }`}
                    >
                      {s.label}
                    </span>
                    <span
                      className={`mt-1 block text-xs leading-relaxed ${
                        active ? 'text-[#2B4F60]' : 'text-slate-500'
                      }`}
                    >
                      {stageCaption(stages, s)}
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
