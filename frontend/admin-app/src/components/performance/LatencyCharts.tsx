/** Biểu đồ độ trễ: p95 ba mốc theo thời gian và phân rã thinking / sinh text / tool. */
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { PerformanceBucket, TimeseriesPoint } from '@shared/index'
import { CHART_COLORS, formatBucket, formatMs } from './format'

interface Props {
  items: TimeseriesPoint[]
  bucket: PerformanceBucket
}

const axisProps = {
  tick: { fontSize: 11, fill: CHART_COLORS.axis },
  tickLine: false,
  axisLine: { stroke: CHART_COLORS.grid },
} as const

function msTick(value: number): string {
  return formatMs(value)
}

export function P95LineChart({ items, bucket }: Props) {
  const data = items.map((p) => ({
    label: formatBucket(p.bucket_start, bucket),
    ttft: p.ttft_p95,
    firstText: p.first_text_p95,
    lastText: p.last_text_p95,
  }))
  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={data} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
        <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="label" {...axisProps} minTickGap={24} />
        <YAxis {...axisProps} tickFormatter={msTick} width={56} />
        <Tooltip formatter={(value) => formatMs(Number(value))} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Line type="monotone" dataKey="ttft" name="TTFT (p95)" stroke={CHART_COLORS.ttft} strokeWidth={2} dot={false} connectNulls />
        <Line type="monotone" dataKey="firstText" name="First text (p95)" stroke={CHART_COLORS.firstText} strokeWidth={2} dot={false} connectNulls />
        <Line type="monotone" dataKey="lastText" name="Last text (p95)" stroke={CHART_COLORS.lastText} strokeWidth={2} dot={false} connectNulls />
      </LineChart>
    </ResponsiveContainer>
  )
}

export function BreakdownBarChart({ items, bucket }: Props) {
  const data = items.map((p) => ({
    label: formatBucket(p.bucket_start, bucket),
    thinking: p.thinking_ms,
    generating: p.generating_ms,
    tool: p.tool_ms,
  }))
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
        <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="label" {...axisProps} minTickGap={24} />
        <YAxis {...axisProps} tickFormatter={msTick} width={56} />
        <Tooltip formatter={(value) => formatMs(Number(value))} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="thinking" name="Thinking" stackId="t" fill={CHART_COLORS.thinking} />
        <Bar dataKey="generating" name="Sinh text" stackId="t" fill={CHART_COLORS.generating} />
        <Bar dataKey="tool" name="Tool" stackId="t" fill={CHART_COLORS.tool} />
      </BarChart>
    </ResponsiveContainer>
  )
}
