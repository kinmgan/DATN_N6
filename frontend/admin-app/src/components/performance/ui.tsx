/** Khối giao diện dùng chung của trang Hiệu năng AI: khung biểu đồ, trạng thái rỗng / lỗi / đang tải. */
import type { ReactNode } from 'react'
import { Loader2 } from 'lucide-react'
import { ErrorAlert } from '@/components/ui/primitives'

/** Khung thẻ chung của admin portal: bo lớn, viền xanh nhạt, bóng rất nhẹ. */
export const CARD_CLASS =
  'bg-surface-elevated border border-[#d8e3df] rounded-2xl shadow-[0_3px_12px_rgba(15,45,59,0.045)]'

export function ChartCard({
  title,
  subtitle,
  hint,
  action,
  children,
  loading,
  className = '',
}: {
  title: string
  subtitle?: string
  hint?: string
  action?: ReactNode
  children: ReactNode
  loading?: boolean
  className?: string
}) {
  return (
    <section className={`${CARD_CLASS} px-5 py-4 flex flex-col ${className}`}>
      <div className={`flex items-center justify-between gap-3 ${subtitle ? 'mb-4' : 'mb-3'}`}>
        <div className="min-w-0" title={hint}>
          <h3 className="text-[14.5px] font-semibold font-heading text-heading">{title}</h3>
          {subtitle && <p className="text-xs text-muted mt-0.5 leading-relaxed">{subtitle}</p>}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {action}
          {loading && <Loader2 className="w-4 h-4 animate-spin text-muted shrink-0" />}
        </div>
      </div>
      {children}
    </section>
  )
}

export function EmptyChart({ message = 'Chưa có dữ liệu trong khoảng thời gian này.' }: { message?: string }) {
  return (
    <div className="h-[260px] flex items-center justify-center text-sm text-muted text-center px-6">
      {message}
    </div>
  )
}

export function LoadingBlock({ height = 260 }: { height?: number }) {
  return (
    <div className="flex items-center justify-center text-muted" style={{ height }}>
      <Loader2 className="w-5 h-5 animate-spin" />
    </div>
  )
}

export function FetchError({ message }: { message: string | null }) {
  return message ? <ErrorAlert message={message} /> : null
}

export function SmallStat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className={`${CARD_CLASS} px-5 py-3.5`} title={hint}>
      <div className="text-xs text-body">{label}</div>
      <div className="text-xl font-medium font-heading text-heading mt-1 tabular-nums">{value}</div>
    </div>
  )
}
