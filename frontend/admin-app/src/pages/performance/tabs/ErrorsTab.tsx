/** Tab 2 – Lỗi: tỷ lệ thành công / lỗi, lý do dừng, lỗi theo nguồn ngoài, lỗi theo thời gian. */
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { performanceService } from '@/services/performanceService'
import { ChartCard, EmptyChart, FetchError, LoadingBlock, SmallStat } from '@/components/performance/ui'
import {
  CHART_COLORS,
  STATUS_LABELS,
  TERMINATION_COLORS,
  TERMINATION_LABELS,
  formatBucket,
  formatPercent,
} from '@/components/performance/format'
import { buildFilter, paramsKey, type TabProps } from '../filters'
import { useFetch } from '../useFetch'

const FALLBACK_COLOR = '#9aa4b2'

export default function ErrorsTab({ params, refreshToken }: TabProps) {
  const key = paramsKey(params, refreshToken)
  const errors = useFetch(() => performanceService.getErrors(buildFilter(params)), key)
  const summary = useFetch(() => performanceService.getSummary(buildFilter(params)), key)

  const e = errors.data
  const s = summary.data
  const loading = errors.loading && !e

  const donut = (e?.by_termination ?? []).map((r) => ({
    name: TERMINATION_LABELS[r.reason] ?? r.reason,
    reason: r.reason,
    value: r.count,
  }))

  const reasonsInSeries = Array.from(new Set((e?.series ?? []).flatMap((p) => Object.keys(p.by_reason))))
  const seriesData = (e?.series ?? []).map((p) => ({
    label: formatBucket(p.bucket_start, e!.bucket),
    ...p.by_reason,
  }))

  return (
    <div className="space-y-5">
      <FetchError message={errors.error ?? summary.error} />

      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <SmallStat label="Tỷ lệ thành công" value={formatPercent(s?.success_rate)} hint="Hoàn thành + ngoài phạm vi, trên các lượt đã kết thúc" />
        <SmallStat label="Tỷ lệ lỗi" value={formatPercent(s?.error_rate)} hint="Lượt ở trạng thái FAILED, trên các lượt đã kết thúc" />
        <SmallStat label="Lượt lỗi / đã hủy" value={`${(e?.by_status.FAILED ?? 0).toLocaleString('vi-VN')} / ${(e?.by_status.CANCELED ?? 0).toLocaleString('vi-VN')}`} />
        <SmallStat label="Ngoài phạm vi" value={(e?.by_status.OUT_OF_SCOPE ?? 0).toLocaleString('vi-VN')} hint="Câu hỏi ngoài phạm vi thẩm định (không phải lỗi hệ thống)" />
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <ChartCard title="Lý do kết thúc phiên điều tra" subtitle="Theo termination_reason của các lượt có chạy agent.">
          {loading ? (
            <LoadingBlock />
          ) : donut.length === 0 ? (
            <EmptyChart />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie data={donut} dataKey="value" nameKey="name" innerRadius={60} outerRadius={95} paddingAngle={2}>
                  {donut.map((d) => (
                    <Cell key={d.reason} fill={TERMINATION_COLORS[d.reason] ?? FALLBACK_COLOR} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          )}
        </ChartCard>

        <ChartCard title="Lỗi theo thời gian" subtitle="Lượt FAILED hoặc kết thúc vì lý do không bình thường, chia theo lý do.">
          {loading ? (
            <LoadingBlock />
          ) : seriesData.length === 0 ? (
            <EmptyChart message="Không có lượt lỗi nào trong khoảng thời gian này." />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={seriesData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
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
          )}
        </ChartCard>
      </section>

      <ChartCard title="Lỗi theo nguồn ngoài" subtitle="Gọi hệ thống ngoài (CIC, T24…) trong kỳ: FAILED và TIMEOUT.">
        {loading ? (
          <LoadingBlock height={120} />
        ) : (e?.external_sources.length ?? 0) === 0 ? (
          <p className="text-sm text-muted py-6 text-center">Không có lượt gọi nguồn ngoài nào trong khoảng thời gian này.</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-heading bg-[#eef5f2] [&>th:first-child]:rounded-l-lg [&>th:last-child]:rounded-r-lg">
                <th className="py-2.5 px-3 font-semibold">Hệ thống</th>
                <th className="py-2.5 px-3 font-semibold text-right">Số lần gọi</th>
                <th className="py-2.5 px-3 font-semibold text-right">Lỗi (FAILED)</th>
                <th className="py-2.5 px-3 font-semibold text-right">Quá thời gian</th>
                <th className="py-2.5 px-3 font-semibold text-right">Tỷ lệ lỗi</th>
              </tr>
            </thead>
            <tbody>
              {e!.external_sources.map((r) => (
                <tr key={r.system_code} className="border-b border-line last:border-0">
                  <td className="py-2.5 font-semibold text-heading">{r.system_code}</td>
                  <td className="py-2.5 text-right tabular-nums">{r.calls.toLocaleString('vi-VN')}</td>
                  <td className="py-2.5 text-right tabular-nums">{r.failed}</td>
                  <td className="py-2.5 text-right tabular-nums">{r.timeout}</td>
                  <td className={`py-2.5 text-right tabular-nums font-semibold ${r.error_rate >= 20 ? 'text-red-600' : 'text-heading'}`}>
                    {formatPercent(r.error_rate)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </ChartCard>

      {e && Object.keys(e.by_status).length > 0 && (
        <p className="text-xs text-muted">
          Trạng thái lượt:{' '}
          {Object.entries(e.by_status)
            .map(([st, n]) => `${STATUS_LABELS[st] ?? st} ${n}`)
            .join(' · ')}
        </p>
      )}
    </div>
  )
}
