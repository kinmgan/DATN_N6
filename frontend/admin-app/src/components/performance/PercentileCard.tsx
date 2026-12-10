/**
 * Thẻ KPI độ trễ của trang Hiệu năng AI.
 *  - P95 là số chính (lớn) — đây là con số admin cần nhìn đầu tiên.
 *  - P50 (và P99 với "Tổng thời gian") là số phụ, nhỏ, nằm dưới một đường kẻ mảnh để ai cần thì xem.
 *  Cả bốn thẻ dùng chung một khung nên luôn thẳng hàng, cao bằng nhau.
 */
import type { LucideIcon } from 'lucide-react'
import type { Percentiles } from '@shared/index'
import { CARD_CLASS } from './ui'
import { formatMs } from './format'

interface BaseProps {
  icon: LucideIcon
  label: string
  /** Giải thích ngắn khi rê chuột (định nghĩa mốc). */
  hint: string
  stats: Percentiles | undefined
  loading: boolean
  /** Các số phụ hiển thị dưới p95. Mặc định chỉ p50. */
  secondary?: ('p50' | 'p99')[]
}

function sampleText(stats: Percentiles | undefined): string {
  if (!stats || stats.count === 0) return 'Chưa có lượt nào đo được mốc này'
  return `${stats.count.toLocaleString('vi-VN')} lượt có số đo`
}

function Secondary({ label, value }: { label: string; value: number | null | undefined }) {
  return (
    <div className="flex items-baseline gap-1.5">
      <span className="text-[11px] font-medium uppercase tracking-wide text-muted">{label}</span>
      <span className="text-sm font-medium text-body tabular-nums">{formatMs(value)}</span>
    </div>
  )
}

export function PercentileCard({ icon: Icon, label, hint, stats, loading, secondary = ['p50'] }: BaseProps) {
  return (
    <div className={`${CARD_CLASS} px-5 py-4 flex flex-col`} title={hint}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[13.5px] font-medium text-body">{label}</span>
        <Icon className="w-5 h-5 stroke-[1.6] text-heading/70 shrink-0" />
      </div>

      {loading ? (
        <div className="space-y-3 animate-pulse mt-4">
          <div className="h-9 w-28 bg-surface rounded" />
          <div className="h-4 w-20 bg-surface rounded" />
        </div>
      ) : (
        <>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-[30px] leading-none font-semibold font-heading text-heading tabular-nums">
              {formatMs(stats?.p95)}
            </span>
            <span className="text-[11px] font-semibold uppercase tracking-wide text-muted">p95</span>
          </div>

          <div className="mt-3 pt-3 border-t border-line flex items-center gap-x-5 gap-y-1 flex-wrap min-h-[2.25rem]">
            {secondary.map((key) => (
              <Secondary key={key} label={key} value={stats?.[key]} />
            ))}
          </div>

          <div className="mt-2 text-[11px] text-muted">{sampleText(stats)}</div>
        </>
      )}
    </div>
  )
}

/** "Tổng thời gian": ngoài p50, hiện thêm p99 để thấy đuôi chậm nhất. */
export function TotalTimeCard(props: Omit<BaseProps, 'secondary'>) {
  return <PercentileCard {...props} secondary={['p50', 'p99']} />
}
