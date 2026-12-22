/**
 * LatencyPipelineCard — 1 thanh ngang gọn hiển thị chuỗi 4 mốc độ trễ:
 *   TTFT → First text → Last text → Tổng thời gian
 * Tối giản chữ: mỗi mốc chỉ hiện tên + số P95 to + P50 nhỏ; chi tiết (số lượt đo, P99, định nghĩa) nằm ở tooltip.
 */
import { ArrowRight, Info } from 'lucide-react'
import type { Percentiles, PerformanceSummary } from '@shared/index'
import { CARD_CLASS } from './ui'
import { DIAGNOSIS_TEXT, formatMs } from './format'

interface StageDef {
  key: string
  label: string
  hint: string
  stats: Percentiles | undefined
}

function buildTooltip(stage: StageDef, includeP99: boolean): string {
  const parts = [stage.hint]
  if (stage.stats) {
    if (includeP99 && stage.stats.p99 != null) {
      parts.push(`P99: ${formatMs(stage.stats.p99)}`)
    }
    parts.push(
      stage.stats.count > 0
        ? `${stage.stats.count.toLocaleString('vi-VN')} lượt có số đo`
        : 'Chưa có lượt đo được mốc này',
    )
  }
  return parts.join(' · ')
}

export function LatencyPipelineCard({
  summary,
  loading,
}: {
  summary: PerformanceSummary | null
  loading: boolean
}) {
  const stages: StageDef[] = [
    {
      key: 'ttft',
      label: 'TTFT',
      hint: 'Thời gian đến token đầu tiên (hàng đợi / prefill)',
      stats: summary?.ttft,
    },
    {
      key: 'first_text',
      label: 'First text',
      hint: 'Thời gian đến chữ đầu tiên của câu trả lời (chậm so với TTFT = thinking lâu)',
      stats: summary?.first_text,
    },
    {
      key: 'last_text',
      label: 'Last text',
      hint: 'Thời gian đến chữ cuối cùng (chậm so với First text = sinh câu trả lời dài)',
      stats: summary?.last_text,
    },
    {
      key: 'total',
      label: 'Tổng thời gian',
      hint: 'Toàn bộ thời gian xử lý lượt hỏi (gồm cả tool & lưu dữ liệu)',
      stats: summary?.total,
    },
  ]

  return (
    <section className={`${CARD_CLASS} overflow-hidden`}>
      <div className="grid grid-cols-2 xl:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-line/80">
        {stages.map((stage, idx) => {
          const isLast = idx === stages.length - 1
          return (
            <div
              key={stage.key}
              title={buildTooltip(stage, isLast)}
              className={`relative px-5 py-3.5 flex flex-col justify-center ${isLast ? 'bg-[#f6faf8]' : ''}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-muted">{stage.label}</span>
                <span className="text-[10px] font-semibold uppercase tracking-wider text-muted/80">P95</span>
              </div>

              {loading ? (
                <div className="h-7 w-28 bg-surface rounded animate-pulse mt-1.5" />
              ) : (
                <div className="mt-1 flex items-baseline gap-2.5 flex-wrap">
                  <span className="text-[24px] leading-none font-semibold font-heading text-heading tabular-nums">
                    {formatMs(stage.stats?.p95)}
                  </span>
                  <span className="text-xs text-muted tabular-nums">
                    P50 {formatMs(stage.stats?.p50)}
                  </span>
                </div>
              )}

              {!isLast && (
                <div
                  aria-hidden="true"
                  className="hidden xl:flex items-center justify-center w-5 h-5 rounded-full bg-surface-elevated border border-[#d8e3df] text-muted absolute -right-2.5 top-1/2 -translate-y-1/2 z-10"
                >
                  <ArrowRight className="w-3 h-3" />
                </div>
              )}
            </div>
          )
        })}
      </div>

      {summary?.diagnosis && summary.turns > 0 && (
        <div className="flex items-center gap-2 text-xs text-body bg-[#eef5f2]/65 border-t border-line/80 px-5 py-2">
          <Info className="w-3.5 h-3.5 text-brand shrink-0" />
          <p className="truncate" title={DIAGNOSIS_TEXT[summary.diagnosis]}>
            <span className="font-semibold text-heading">Chẩn đoán: </span>
            {DIAGNOSIS_TEXT[summary.diagnosis]}
          </p>
        </div>
      )}
    </section>
  )
}
