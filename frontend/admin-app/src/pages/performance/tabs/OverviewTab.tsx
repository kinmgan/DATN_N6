/**
 * Tab 1 – Tổng quan Hiệu năng AI (tối giản, ưu tiên biểu đồ lên ngay màn hình đầu):
 *   1. Thanh chuỗi 4 mốc độ trễ (TTFT → First text → Last text → Tổng) + 1 dòng Chẩn đoán.
 *   2. Hai biểu đồ độ trễ (hiện trọn vẹn trên màn hình đầu).
 *   3. Hai biểu đồ Lỗi & Phản hồi chuyên viên (ngang hàng bên dưới).
 */
import { useState } from 'react'
import { ArrowUpRight } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { FeedbackSummary, PerformanceSummary } from '@shared/index'
import { performanceService } from '@/services/performanceService'
import { BreakdownBarChart, P95LineChart } from '@/components/performance/LatencyCharts'
import { LatencyPipelineCard } from '@/components/performance/LatencyPipelineCard'
import { ChartCard, EmptyChart, FetchError, LoadingBlock } from '@/components/performance/ui'
import {
  CHART_COLORS,
  REASON_LABELS,
  TERMINATION_COLORS,
  TERMINATION_LABELS,
  formatBucket,
  formatPercent,
} from '@/components/performance/format'
import { buildFilter, paramsKey, type TabProps, type TurnQuickFilter } from '../filters'
import { useFetch } from '../useFetch'

const FALLBACK_COLOR = '#9aa4b2'

interface Props extends TabProps {
  summary: PerformanceSummary | null
  summaryLoading: boolean
  summaryError: string | null
  fbSummary: FeedbackSummary | null
  fbSummaryError: string | null
  onJumpToTurns: (filter: TurnQuickFilter) => void
}

export default function OverviewTab({
  params,
  refreshToken,
  summary,
  summaryLoading,
  summaryError,
  fbSummary,
  fbSummaryError,
  onJumpToTurns,
}: Props) {
  const key = paramsKey(params, refreshToken)
  const [errorChartMode, setErrorChartMode] = useState<'series' | 'reason'>('series')

  const series = useFetch(() => performanceService.getTimeseries(buildFilter(params)), key)
  const errors = useFetch(() => performanceService.getErrors(buildFilter(params)), key)
  const fbTrend = useFetch(() => performanceService.getFeedbackTrend(buildFilter(params)), key)

  const e = errors.data
  const loadingErrors = errors.loading && !e
  const hasSeries = (series.data?.items.length ?? 0) > 0

  const donut = (e?.by_termination ?? []).map((r) => ({
    name: TERMINATION_LABELS[r.reason] ?? r.reason,
    reason: r.reason,
    value: r.count,
  }))
  const reasonsInSeries = Array.from(new Set((e?.series ?? []).flatMap((p) => Object.keys(p.by_reason))))
  const errorSeriesData = (e?.series ?? []).map((p) => ({
    label: formatBucket(p.bucket_start, e!.bucket),
    ...p.by_reason,
  }))

  const fbTrendData = (fbTrend.data?.items ?? []).map((p) => ({
    label: formatBucket(p.bucket_start, fbTrend.data!.bucket),
    good: p.good,
    bad: p.bad,
  }))

  const externalSources = e?.external_sources ?? []
  const topReasons = fbSummary?.top_reasons ?? []
  const maxReasonCount = topReasons[0]?.count ?? 1
  const fbBadCount = fbSummary?.bad_count ?? 0

  const firstError = summaryError ?? series.error ?? errors.error ?? fbSummaryError ?? fbTrend.error

  return (
    <div className="space-y-4">
      <FetchError message={firstError} />

      {/* 1. Chuỗi 4 mốc độ trễ siêu gọn + 1 dòng Chẩn đoán */}
      <LatencyPipelineCard summary={summary} loading={summaryLoading} />

      {/* 2. Hai biểu đồ độ trễ — hiện ngay trên màn hình đầu */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Độ trễ P95 theo thời gian"
          hint="TTFT, First text và Last text; khoảng cách giữa các đường cho biết chậm ở thinking hay sinh text."
          loading={series.loading && !!series.data}
        >
          {series.loading && !series.data ? (
            <LoadingBlock />
          ) : hasSeries ? (
            <P95LineChart items={series.data!.items} bucket={series.data!.bucket} />
          ) : (
            <EmptyChart />
          )}
        </ChartCard>

        <ChartCard
          title="Thời gian trung bình mỗi lượt"
          hint="Phân rã trung bình: Thinking · Sinh text · Tool."
          loading={series.loading && !!series.data}
        >
          {series.loading && !series.data ? (
            <LoadingBlock />
          ) : hasSeries ? (
            <BreakdownBarChart items={series.data!.items} bucket={series.data!.bucket} />
          ) : (
            <EmptyChart />
          )}
        </ChartCard>
      </section>

      {/* 3. Lỗi & Phản hồi chuyên viên */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <ChartCard
          title="Lỗi & Lý do dừng"
          loading={errors.loading && !!e}
          action={
            <div className="inline-flex rounded-full border border-[#cfdcd7] bg-page p-0.5 text-[11px]">
              <button
                type="button"
                onClick={() => setErrorChartMode('series')}
                className={`px-2.5 py-0.5 rounded-full cursor-pointer transition ${
                  errorChartMode === 'series'
                    ? 'bg-brand text-brand-foreground font-semibold'
                    : 'text-body hover:text-heading'
                }`}
              >
                Theo thời gian
              </button>
              <button
                type="button"
                onClick={() => setErrorChartMode('reason')}
                className={`px-2.5 py-0.5 rounded-full cursor-pointer transition ${
                  errorChartMode === 'reason'
                    ? 'bg-brand text-brand-foreground font-semibold'
                    : 'text-body hover:text-heading'
                }`}
              >
                Lý do dừng
              </button>
            </div>
          }
        >
          {loadingErrors ? (
            <LoadingBlock height={230} />
          ) : errorChartMode === 'series' ? (
            errorSeriesData.length === 0 ? (
              <EmptyChart message="Không có lượt lỗi nào trong kỳ." />
            ) : (
              <ResponsiveContainer width="100%" height={230}>
                <BarChart data={errorSeriesData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: CHART_COLORS.axis }} tickLine={false} minTickGap={24} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: CHART_COLORS.axis }} tickLine={false} width={32} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  {reasonsInSeries.map((reason) => (
                    <Bar
                      key={reason}
                      dataKey={reason}
                      name={TERMINATION_LABELS[reason] ?? reason}
                      stackId="e"
                      fill={TERMINATION_COLORS[reason] ?? FALLBACK_COLOR}
                    />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            )
          ) : donut.length === 0 ? (
            <EmptyChart />
          ) : (
            <ResponsiveContainer width="100%" height={230}>
              <PieChart>
                <Pie data={donut} dataKey="value" nameKey="name" innerRadius={55} outerRadius={88} paddingAngle={2}>
                  {donut.map((d) => (
                    <Cell key={d.reason} fill={TERMINATION_COLORS[d.reason] ?? FALLBACK_COLOR} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          )}

          {externalSources.length > 0 && (
            <div className="mt-4 pt-3 border-t border-line/80">
              <div className="text-xs font-semibold text-heading mb-2">Nguồn ngoài (CIC, T24…)</div>
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-heading bg-[#eef5f2] [&>th:first-child]:rounded-l-md [&>th:last-child]:rounded-r-md">
                    <th className="py-1.5 px-2.5 font-semibold">Hệ thống</th>
                    <th className="py-1.5 px-2.5 font-semibold text-right">Gọi</th>
                    <th className="py-1.5 px-2.5 font-semibold text-right">Lỗi</th>
                    <th className="py-1.5 px-2.5 font-semibold text-right">Timeout</th>
                    <th className="py-1.5 px-2.5 font-semibold text-right">Tỷ lệ lỗi</th>
                  </tr>
                </thead>
                <tbody>
                  {externalSources.map((r) => (
                    <tr key={r.system_code} className="border-b border-line/60 last:border-0">
                      <td className="py-1.5 px-2.5 font-semibold text-heading">{r.system_code}</td>
                      <td className="py-1.5 px-2.5 text-right tabular-nums">{r.calls.toLocaleString('vi-VN')}</td>
                      <td className="py-1.5 px-2.5 text-right tabular-nums">{r.failed}</td>
                      <td className="py-1.5 px-2.5 text-right tabular-nums">{r.timeout}</td>
                      <td
                        className={`py-1.5 px-2.5 text-right tabular-nums font-semibold ${
                          r.error_rate >= 20 ? 'text-red-600' : 'text-heading'
                        }`}
                      >
                        {formatPercent(r.error_rate)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Phản hồi chuyên viên"
          loading={fbTrend.loading && !!fbTrend.data}
          action={
            fbBadCount > 0 ? (
              <button
                type="button"
                onClick={() => onJumpToTurns('bad_feedback')}
                className="inline-flex items-center gap-0.5 text-xs text-brand font-medium hover:underline cursor-pointer"
              >
                {fbBadCount} chưa tốt <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            ) : undefined
          }
        >
          {fbTrend.loading && !fbTrend.data ? (
            <LoadingBlock height={230} />
          ) : fbTrendData.length === 0 ? (
            <EmptyChart message="Chưa có đánh giá nào trong kỳ." />
          ) : (
            <ResponsiveContainer width="100%" height={230}>
              <BarChart data={fbTrendData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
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

          {topReasons.length > 0 && (
            <div className="mt-4 pt-3 border-t border-line/80 space-y-2">
              <div className="text-xs font-semibold text-heading">Nguyên nhân chưa tốt nhiều nhất</div>
              <ul className="space-y-1.5">
                {topReasons.slice(0, 3).map((item, idx) => {
                  const widthPct = Math.max(8, Math.round((item.count / maxReasonCount) * 100))
                  const label = REASON_LABELS[item.reason] ?? item.reason
                  return (
                    <li key={item.reason}>
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="text-body truncate" title={label}>
                          {label}
                        </span>
                        <span className="text-red-600 font-semibold tabular-nums shrink-0">{item.count}</span>
                      </div>
                      <div className="h-1.5 bg-[#eef5f2] rounded-full overflow-hidden mt-1">
                        <div
                          className={`h-full rounded-full ${idx === 0 ? 'bg-red-500' : 'bg-red-400/80'}`}
                          style={{ width: `${widthPct}%` }}
                        />
                      </div>
                    </li>
                  )
                })}
              </ul>
            </div>
          )}
        </ChartCard>
      </section>
    </div>
  )
}
