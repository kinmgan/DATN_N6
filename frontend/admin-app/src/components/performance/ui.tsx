/** Khối giao diện dùng chung của trang Hiệu năng AI: khung biểu đồ, trạng thái rỗng / lỗi / đang tải. */
import type { ReactNode } from 'react'
import { Loader2 } from 'lucide-react'
import { ErrorAlert } from '@/components/ui/primitives'

export function ChartCard({
  title,
  subtitle,
  children,
  loading,
  className = '',
}: {
  title: string
  subtitle?: string
  children: ReactNode
  loading?: boolean
  className?: string
}) {
  return (
    <section className={`bg-surface-elevated border border-line rounded-xl p-4 ${className}`}>
      <div className="flex items-start justify-between gap-2 mb-3">
        <div>
          <h3 className="text-sm font-semibold font-heading text-heading">{title}</h3>
          {subtitle && <p className="text-xs text-muted mt-0.5">{subtitle}</p>}
        </div>
        {loading && <Loader2 className="w-4 h-4 animate-spin text-muted shrink-0" />}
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
    <div className="bg-surface-elevated border border-line rounded-xl px-4 py-3" title={hint}>
      <div className="text-xs text-muted">{label}</div>
      <div className="text-xl font-bold font-heading text-heading mt-0.5">{value}</div>
    </div>
  )
}
