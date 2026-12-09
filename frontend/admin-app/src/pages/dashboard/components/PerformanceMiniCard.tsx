/**
 * PerformanceMiniCard — Thẻ nhỏ trên dashboard: p95 tổng thời gian và tỷ lệ lỗi (7 ngày), link sang /performance.
 * Tự tải dữ liệu để dashboard không phải biết chi tiết trang Hiệu năng AI.
 */
import { Gauge } from 'lucide-react'
import { Link } from 'react-router'
import { performanceService } from '@/services/performanceService'
import { formatMs, formatPercent } from '@/components/performance/format'
import { DEFAULT_PARAMS, buildFilter } from '@/pages/performance/filters'
import { useFetch } from '@/pages/performance/useFetch'

export function PerformanceMiniCard() {
  const { data, loading, error } = useFetch(() => performanceService.getSummary(buildFilter(DEFAULT_PARAMS)), 'dashboard')
  const hasData = !!data && data.turns > 0
  const errorTone = (data?.error_rate ?? 0) >= 10 ? 'text-red-600' : 'text-heading'

  return (
    <Link
      to="/performance"
      className="bg-white border border-slate-200/80 shadow-sm rounded-xl p-4 flex flex-col gap-3 h-full min-h-0 hover:border-blue-300 hover:shadow-md transition"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Gauge className="w-4 h-4 text-blue-600" />
          <h3 className="font-semibold font-heading text-heading text-sm">Hiệu năng AI</h3>
        </div>
        <span className="text-xs text-muted">7 ngày gần nhất</span>
      </div>

      {loading && !data ? (
        <div className="space-y-3 animate-pulse">
          <div className="h-9 w-24 bg-slate-100 rounded" />
          <div className="h-9 w-20 bg-slate-100 rounded" />
        </div>
      ) : error ? (
        <p className="text-sm text-red-600">Không tải được số liệu hiệu năng.</p>
      ) : !hasData ? (
        <p className="py-4 text-center text-sm text-muted">Chưa có lượt hỏi nào trong 7 ngày qua.</p>
      ) : (
        <div className="grid grid-cols-2 gap-3">
          <div>
            <div className="text-[11px] text-muted uppercase tracking-wide">Tổng thời gian p95</div>
            <div className="text-2xl font-bold font-heading text-heading leading-tight">{formatMs(data.total.p95)}</div>
          </div>
          <div>
            <div className="text-[11px] text-muted uppercase tracking-wide">Tỷ lệ lỗi</div>
            <div className={`text-2xl font-bold font-heading leading-tight ${errorTone}`}>{formatPercent(data.error_rate)}</div>
          </div>
        </div>
      )}
      <span className="mt-auto text-xs text-blue-600 font-medium">Xem chi tiết →</span>
    </Link>
  )
}
