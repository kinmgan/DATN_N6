import type { AppraisalFlowStep, AppraisalFlowStepStatus } from '@shared/index'
import { AlertTriangle, Check, Clock, Loader2, Lock, XCircle } from 'lucide-react'
import type { ReactNode } from 'react'

const STATUS_STYLE: Record<AppraisalFlowStepStatus, { label: string; className: string; icon: ReactNode }> = {
  DONE: { label: 'Đã có nháp', className: 'border-emerald-200 bg-emerald-50 text-emerald-800', icon: <Check className="w-3.5 h-3.5" /> },
  READY: { label: 'Sẵn sàng in', className: 'border-emerald-200 bg-emerald-50 text-emerald-800', icon: <Check className="w-3.5 h-3.5" /> },
  GENERATING: { label: 'Đang sinh', className: 'border-accent/50 bg-champagne-light text-heading', icon: <Loader2 className="w-3.5 h-3.5 animate-spin" /> },
  PARTIAL: { label: 'Chưa đủ', className: 'border-accent/50 bg-champagne-light text-heading', icon: <Clock className="w-3.5 h-3.5" /> },
  FAILED: { label: 'Có lỗi', className: 'border-red-200 bg-red-50 text-red-700', icon: <XCircle className="w-3.5 h-3.5" /> },
  BLOCKED: { label: 'Chờ sàng lọc', className: 'border-line bg-surface text-muted', icon: <Lock className="w-3.5 h-3.5" /> },
  WAITING: { label: 'Chờ', className: 'border-line bg-surface text-muted', icon: <Clock className="w-3.5 h-3.5" /> },
}

const SCREENING_STEP = 2

interface FlowStepperProps {
  steps: AppraisalFlowStep[]
  activePageId?: string
  /** Bước 2 hiện kết quả sàng lọc thay cho trạng thái sinh */
  screeningLabel?: { label: string; className: string } | null
  onOpenPage: (pageId: string) => void
}

/** Thanh 6 bước của quy trình thẩm định (chung cho cả hồ sơ). Bấm một bước để mở trang đầu tiên của bước đó. */
export function FlowStepper({ steps, activePageId, screeningLabel, onOpenPage }: FlowStepperProps) {
  return (
    <ol className="grid grid-cols-3 lg:grid-cols-6 gap-1.5 appraisal-noprint" aria-label="Các bước thẩm định">
      {steps.map((s) => {
        const style = STATUS_STYLE[s.status]
        const override = s.step === SCREENING_STEP && screeningLabel ? screeningLabel : null
        const active = activePageId !== undefined && s.page_ids.includes(activePageId)
        const clickable = s.page_ids.length > 0
        const content = (
          <>
            <span className="block text-[11px] font-semibold leading-tight">
              {s.step}. {s.label}
            </span>
            <span className="mt-0.5 inline-flex items-center gap-1 text-[11px]">
              {override ? <AlertTriangle className="w-3.5 h-3.5" /> : style.icon}
              {override ? override.label : style.label}
            </span>
          </>
        )
        const className = `w-full h-full rounded-lg border px-2 py-1.5 text-left ${override ? override.className : style.className} ${
          active ? 'ring-2 ring-brand/60' : ''
        }`
        return (
          <li key={s.step}>
            {clickable ? (
              <button type="button" onClick={() => onOpenPage(s.page_ids[0])} className={`${className} cursor-pointer hover:brightness-95`} aria-current={active ? 'step' : undefined}>
                {content}
              </button>
            ) : (
              <div className={className}>{content}</div>
            )}
          </li>
        )
      })}
    </ol>
  )
}
