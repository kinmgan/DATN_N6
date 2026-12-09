/**
 * Thẻ KPI độ trễ của trang Hiệu năng AI.
 *  - `PercentileCard`: hiện p50 và p95 cùng cỡ chữ (p95 đậm hơn) cho TTFT / First text / Last text.
 *  - `TotalTimeCard`: p95 là số lớn duy nhất; p99 nhỏ, nhạt ở dưới để không phân tán.
 */
import type { LucideIcon } from 'lucide-react'
import type { Percentiles } from '@shared/index'
import { formatMs } from './format'

interface BaseProps {
  icon: LucideIcon
  label: string
  /** Giải thích ngắn khi rê chuột (định nghĩa mốc). */
  hint: string
  stats: Percentiles | undefined
  loading: boolean
}

function CardShell({
  icon: Icon,
  label,
  hint,
  loading,
  children,
  footer,
}: Omit<BaseProps, 'stats'> & { children: React.ReactNode; footer: React.ReactNode }) {
  return (
    <div className="bg-surface-elevated border border-[#d8e3df] shadow-[0_3px_12px_rgba(15,45,59,0.045)] rounded-2xl px-5 py-4 flex flex-col gap-3" title={hint}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[13.5px] font-medium text-body">{label}</span>
        <Icon className="w-5 h-5 stroke-[1.6] text-heading/70 shrink-0" />
      </div>
      {loading ? (
        <div className="space-y-2 animate-pulse">
          <div className="h-8 w-28 bg-surface rounded" />
          <div className="h-3 w-20 bg-surface rounded" />
        </div>
      ) : (
        <>
          {children}
          <div className="text-[11px] text-muted">{footer}</div>
        </>
      )}
    </div>
  )
}

function sampleText(stats: Percentiles | undefined): string {
  if (!stats || stats.count === 0) return 'Chưa có lượt nào đo được mốc này'
  return `${stats.count.toLocaleString('vi-VN')} lượt có số đo`
}

export function PercentileCard({ stats, ...rest }: BaseProps) {
  return (
    <CardShell {...rest} footer={sampleText(stats)}>
      <div className="flex items-end gap-6">
        <div>
          <div className="text-[11px] font-medium text-muted uppercase tracking-wide">p50</div>
          <div className="text-2xl leading-tight font-semibold text-body">{formatMs(stats?.p50)}</div>
        </div>
        <div>
          <div className="text-[11px] font-medium text-muted uppercase tracking-wide">p95</div>
          <div className="text-2xl leading-tight font-bold text-heading">{formatMs(stats?.p95)}</div>
        </div>
      </div>
    </CardShell>
  )
}

export function TotalTimeCard({ stats, ...rest }: BaseProps) {
  return (
    <CardShell {...rest} footer={sampleText(stats)}>
      <div>
        <div className="text-[11px] font-medium text-muted uppercase tracking-wide">p95</div>
        <div className="text-3xl leading-tight font-bold text-heading">{formatMs(stats?.p95)}</div>
        <div className="mt-1 text-xs text-silver">
          p99 <span className="tabular-nums">{formatMs(stats?.p99)}</span>
        </div>
      </div>
    </CardShell>
  )
}
