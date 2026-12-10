/** Tab 3 – Phản hồi: chất lượng phản hồi AI theo đánh giá của chuyên viên, xu hướng và danh sách chưa tốt. */
import { useState } from 'react'
import { ExternalLink } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { performanceService } from '@/services/performanceService'
import { FeedbackQualityPanel } from '@/components/performance/FeedbackQualityPanel'
import { ChartCard, EmptyChart, FetchError, LoadingBlock } from '@/components/performance/ui'
import { CHART_COLORS, REASON_LABELS, formatBucket, formatDateTime } from '@/components/performance/format'
import { buildFilter, paramsKey, type TabProps } from '../filters'
import { useFetch } from '../useFetch'

const PAGE_SIZE = 10

interface Props extends TabProps {
  /** Mở drawer chi tiết lượt (tab Lượt chạy). */
  onOpenTurn: (turnId: string) => void
}

export default function FeedbackTab({ params, refreshToken, onOpenTurn }: Props) {
  const key = paramsKey(params, refreshToken)
  const [offset, setOffset] = useState(0)
  const [offsetKey, setOffsetKey] = useState(key)
  if (offsetKey !== key) {
    // Đổi bộ lọc -> về trang đầu (cập nhật state ngay trong lúc render theo khuyến nghị của React)
    setOffsetKey(key)
    setOffset(0)
  }

  const summary = useFetch(() => {
    const f = buildFilter(params)
    return performanceService.getFeedbackSummary({ since: f.since, until: f.until })
  }, key)
  const trend = useFetch(() => performanceService.getFeedbackTrend(buildFilter(params)), key)
  const list = useFetch(
    () => performanceService.listFeedback(buildFilter(params), { rating: 'BAD', offset, limit: PAGE_SIZE }),
    `${key}|${offset}`,
  )

  const trendData = (trend.data?.items ?? []).map((p) => ({
    label: formatBucket(p.bucket_start, trend.data!.bucket),
    good: p.good,
    bad: p.bad,
  }))
  const total = list.data?.total ?? 0

  return (
    <div className="space-y-5">
      <FetchError message={summary.error ?? trend.error ?? list.error} />

      <section className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        <FeedbackQualityPanel data={summary.data} loading={summary.loading && !summary.data} showRecent={false} />
        <ChartCard
          className="lg:col-span-2"
          title="Đánh giá theo thời gian"
          subtitle="Số đánh giá Tốt và Chưa tốt của chuyên viên trong kỳ."
        >
          {trend.loading && !trend.data ? (
            <LoadingBlock />
          ) : trendData.length === 0 ? (
            <EmptyChart message="Chưa có đánh giá nào trong khoảng thời gian này." />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={trendData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: CHART_COLORS.axis }} tickLine={false} minTickGap={24} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: CHART_COLORS.axis }} tickLine={false} width={32} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="good" name="Tốt" stackId="f" fill={CHART_COLORS.good} />
                <Bar dataKey="bad" name="Chưa tốt" stackId="f" fill={CHART_COLORS.bad} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </ChartCard>
      </section>

      <ChartCard title="Phản hồi chưa tốt" subtitle={`${total.toLocaleString('vi-VN')} phản hồi trong kỳ`} loading={list.loading && !!list.data}>
        {list.loading && !list.data ? (
          <LoadingBlock height={120} />
        ) : (list.data?.items.length ?? 0) === 0 ? (
          <p className="text-sm text-muted py-6 text-center">Không có phản hồi chưa tốt nào trong khoảng thời gian này.</p>
        ) : (
          <ul className="divide-y divide-line">
            {list.data!.items.map((fb) => (
              <li key={fb.feedback_id} className="py-3 flex flex-col gap-1.5">
                <div className="flex items-center justify-between gap-3 text-xs">
                  <span className="font-semibold text-heading">{fb.username}</span>
                  <span className="text-muted">{formatDateTime(fb.created_at)}</span>
                </div>
                <p className="text-sm text-body line-clamp-2">&ldquo;{fb.user_query}&rdquo;</p>
                {fb.reasons.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {fb.reasons.map((r) => (
                      <span key={r} className="px-2 py-0.5 rounded-full text-[11px] bg-red-50 text-red-700 border border-red-200">
                        {REASON_LABELS[r] ?? r}
                      </span>
                    ))}
                  </div>
                )}
                {fb.comment && <p className="text-xs text-muted italic">{fb.comment}</p>}
                <div className="flex items-center gap-3 text-xs">
                  <button
                    type="button"
                    onClick={() => onOpenTurn(fb.turn_id)}
                    className="text-brand font-medium hover:underline cursor-pointer"
                  >
                    Xem số đo của lượt
                  </button>
                  {fb.langfuse_url && (
                    <a
                      href={fb.langfuse_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-brand font-medium hover:underline"
                    >
                      <ExternalLink className="w-3 h-3" /> Langfuse
                    </a>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
        {total > PAGE_SIZE && (
          <div className="flex items-center justify-between pt-3 mt-1 border-t border-line text-xs text-muted">
            <span>
              {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} / {total}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={offset <= 0}
                onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                className="px-3.5 py-1 rounded-full border border-[#cfdcd7] bg-surface-elevated hover:bg-surface disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                Trước
              </button>
              <button
                type="button"
                disabled={offset + PAGE_SIZE >= total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
                className="px-3.5 py-1 rounded-full border border-[#cfdcd7] bg-surface-elevated hover:bg-surface disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                Sau
              </button>
            </div>
          </div>
        )}
      </ChartCard>
    </div>
  )
}
