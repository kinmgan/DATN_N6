/** Tab 1 – Độ trễ: 4 thẻ KPI, p95 ba mốc theo thời gian, phân rã thinking / sinh text / tool. */
import { Flag, Hourglass, MessageSquareText, Timer } from 'lucide-react'
import { performanceService } from '@/services/performanceService'
import { BreakdownBarChart, P95LineChart } from '@/components/performance/LatencyCharts'
import { PercentileCard, TotalTimeCard } from '@/components/performance/PercentileCard'
import { ChartCard, EmptyChart, FetchError, LoadingBlock, SmallStat } from '@/components/performance/ui'
import { DIAGNOSIS_TEXT, formatMs, formatPercent } from '@/components/performance/format'
import { buildFilter, paramsKey, type TabProps } from '../filters'
import { useFetch } from '../useFetch'

export default function LatencyTab({ params, refreshToken }: TabProps) {
  const key = paramsKey(params, refreshToken)
  const summary = useFetch(() => performanceService.getSummary(buildFilter(params)), key)
  const series = useFetch(() => performanceService.getTimeseries(buildFilter(params)), key)

  const s = summary.data
  const loadingCards = summary.loading && !s
  const hasSeries = (series.data?.items.length ?? 0) > 0

  return (
    <div className="space-y-4">
      <FetchError message={summary.error ?? series.error} />

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
        <PercentileCard
          icon={Timer}
          label="TTFT (first token)"
          hint="Từ lúc nhận câu hỏi đến token đầu tiên của mô hình (kể cả token suy luận). Lớn = hàng đợi / prefill của máy chủ mô hình."
          stats={s?.ttft}
          loading={loadingCards}
        />
        <PercentileCard
          icon={Hourglass}
          label="First text"
          hint="Từ lúc nhận câu hỏi đến chữ đầu tiên của câu trả lời. First text lớn khi TTFT nhỏ = mô hình thinking lâu."
          stats={s?.first_text}
          loading={loadingCards}
        />
        <PercentileCard
          icon={MessageSquareText}
          label="Last text"
          hint="Từ lúc nhận câu hỏi đến chữ cuối của câu trả lời (mô hình sinh xong). Last text lớn khi First text nhỏ = mô hình sinh dài."
          stats={s?.last_text}
          loading={loadingCards}
        />
        <TotalTimeCard
          icon={Flag}
          label="Tổng thời gian"
          hint="Từ lúc nhận câu hỏi đến khi lượt kết thúc (gồm cả công cụ, phân loại ý định, lưu dữ liệu)."
          stats={s?.total}
          loading={loadingCards}
        />
      </section>

      {s?.diagnosis && s.turns > 0 && (
        <p className="text-sm text-body bg-champagne-light/60 border border-accent/30 rounded-lg px-4 py-2.5">
          <span className="font-semibold text-heading">Chẩn đoán: </span>
          {DIAGNOSIS_TEXT[s.diagnosis]}
        </p>
      )}

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <ChartCard
          title="Độ trễ p95 theo thời gian"
          subtitle="TTFT, First text và Last text; khoảng cách giữa các đường cho biết chậm ở thinking hay ở sinh text."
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
          subtitle="Thinking · Sinh text · Tool (chỉ tính các lượt đo được mốc)."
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

      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <SmallStat label="Số lượt hỏi trong kỳ" value={s ? s.turns.toLocaleString('vi-VN') : '—'} />
        <SmallStat label="Số bước điều tra trung bình" value={s?.avg_steps ?? '—'} hint="Trung bình iteration_steps của các lượt có chạy agent" />
        <SmallStat label="Tỷ lệ thành công" value={formatPercent(s?.success_rate)} hint="Hoàn thành + ngoài phạm vi, trên các lượt đã kết thúc" />
        <SmallStat
          label="Thinking / Sinh text / Tool (TB)"
          value={
            s ? (
              <span className="text-base">
                {formatMs(s.breakdown.thinking_ms)} · {formatMs(s.breakdown.generating_ms)} ·{' '}
                {formatMs(s.breakdown.tool_ms)}
              </span>
            ) : (
              '—'
            )
          }
        />
      </section>
    </div>
  )
}
