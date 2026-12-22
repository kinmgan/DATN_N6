/**
 * Trang Hiệu năng AI — /performance (Admin)
 *
 * Bộ lọc chung (khoảng thời gian, nguồn lượt, model) + 2 tab (Tổng quan · Lượt chạy)
 * kèm 3 chỉ số sức khỏe dạng pill gọn ngay trên thanh tab.
 */
import { useCallback, useState } from 'react'
import { useSearchParams } from 'react-router'
import { RefreshCw } from 'lucide-react'
import type { PerformanceOrigin } from '@shared/index'
import { AdminLayout } from '@/components/layout/AdminLayout'
import { TurnDetailDrawer } from '@/components/performance/TurnDetailDrawer'
import { formatPercent } from '@/components/performance/format'
import { performanceService } from '@/services/performanceService'
import {
  DEFAULT_PARAMS,
  ORIGIN_OPTIONS,
  RANGE_OPTIONS,
  TURN_QUICK_FILTERS,
  buildFilter,
  paramsKey,
  type PerformanceParams,
  type RangeKey,
  type TurnQuickFilter,
} from './filters'
import { useFetch } from './useFetch'
import OverviewTab from './tabs/OverviewTab'
import TurnsTab from './tabs/TurnsTab'

type TabKey = 'overview' | 'turns'

const TABS: { value: TabKey; label: string }[] = [
  { value: 'overview', label: 'Tổng quan' },
  { value: 'turns', label: 'Lượt chạy' },
]

function parseParams(sp: URLSearchParams): {
  params: PerformanceParams
  tab: TabKey
  turnFilter: TurnQuickFilter
} {
  const range = RANGE_OPTIONS.some((r) => r.value === sp.get('range'))
    ? (sp.get('range') as RangeKey)
    : DEFAULT_PARAMS.range
  const origin = ORIGIN_OPTIONS.some((o) => o.value === sp.get('origin'))
    ? (sp.get('origin') as PerformanceOrigin)
    : DEFAULT_PARAMS.origin
  const models = (sp.get('models') ?? '').split(',').filter(Boolean)

  const rawTab = sp.get('tab')
  const tab: TabKey = rawTab === 'turns' ? 'turns' : 'overview'

  const rawFilter = sp.get('filter')
  const turnFilter: TurnQuickFilter = TURN_QUICK_FILTERS.some((f) => f.value === rawFilter)
    ? (rawFilter as TurnQuickFilter)
    : 'slowest'

  return { params: { range, origin, models }, tab, turnFilter }
}

export default function PerformancePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { params, tab, turnFilter } = parseParams(searchParams)
  const [refreshToken, setRefreshToken] = useState(0)
  const [openTurnId, setOpenTurnId] = useState<string | null>(null)

  const update = useCallback(
    (patch: Partial<PerformanceParams> & { tab?: TabKey; turnFilter?: TurnQuickFilter }) => {
      const current = parseParams(searchParams)
      const next = { ...current.params, ...patch }
      const nextTab = patch.tab ?? current.tab
      const nextFilter = patch.turnFilter ?? current.turnFilter

      const sp = new URLSearchParams()
      if (next.range !== DEFAULT_PARAMS.range) sp.set('range', next.range)
      if (next.origin !== DEFAULT_PARAMS.origin) sp.set('origin', next.origin)
      if (next.models.length) sp.set('models', next.models.join(','))
      if (nextTab !== 'overview') sp.set('tab', nextTab)
      if (nextTab === 'turns' && nextFilter !== 'slowest') sp.set('filter', nextFilter)
      setSearchParams(sp, { replace: true })
    },
    [searchParams, setSearchParams],
  )

  const key = paramsKey(params, refreshToken)

  // Danh sách model có số đo trong kỳ (không lọc theo chính nó) cho các chip lọc
  const models = useFetch(
    () => performanceService.listModels(buildFilter({ ...params, models: [] })),
    `${params.range}|${params.origin}|${refreshToken}`,
  )

  // Tải 1 lần ở trang chính để vừa hiện pill sức khỏe trên thanh tab vừa truyền xuống OverviewTab
  const summary = useFetch(() => performanceService.getSummary(buildFilter(params)), key)
  const fbSummary = useFetch(() => {
    const f = buildFilter(params)
    return performanceService.getFeedbackSummary({ since: f.since, until: f.until })
  }, key)

  const toggleModel = (name: string) =>
    update({ models: params.models.includes(name) ? params.models.filter((m) => m !== name) : [...params.models, name] })

  const handleJumpToTurns = (filter: TurnQuickFilter) => {
    update({ tab: 'turns', turnFilter: filter })
  }

  const s = summary.data
  const fb = fbSummary.data
  const errorHigh = (s?.error_rate ?? 0) >= 10
  const fbTotal = fb?.total ?? 0

  return (
    <AdminLayout>
      <div className="max-w-7xl mx-auto space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between gap-3">
          <h1 className="text-[22px] font-semibold tracking-tight font-heading text-heading">Hiệu năng AI</h1>
          <button
            type="button"
            onClick={() => setRefreshToken((t) => t + 1)}
            title="Làm mới"
            aria-label="Làm mới"
            className="inline-flex items-center justify-center px-3 py-2 rounded-full border border-line bg-surface-elevated text-muted hover:text-heading hover:bg-surface transition shadow-2xs cursor-pointer"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>

        {/* Bộ lọc chung dạng pill */}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2.5">
          <div
            className="inline-flex rounded-full border border-[#cfdcd7] bg-surface-elevated p-0.5 shadow-2xs"
            role="group"
            aria-label="Khoảng thời gian"
          >
            {RANGE_OPTIONS.map((r) => (
              <button
                key={r.value}
                type="button"
                onClick={() => update({ range: r.value })}
                className={`px-3.5 py-1.5 rounded-full text-xs cursor-pointer transition ${
                  params.range === r.value ? 'bg-brand text-brand-foreground font-semibold' : 'text-body hover:text-heading'
                }`}
              >
                {r.label}
              </button>
            ))}
          </div>

          <select
            value={params.origin}
            onChange={(e) => update({ origin: e.target.value as PerformanceOrigin })}
            aria-label="Nguồn lượt"
            className="px-4 py-1.5 rounded-full bg-surface-elevated border border-[#cfdcd7] text-sm text-heading shadow-2xs focus:outline-none focus:ring-2 focus:ring-brand/15 cursor-pointer"
          >
            {ORIGIN_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>

          {(models.data?.length ?? 0) > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm text-muted">Model</span>
              {models.data!.map((m) => {
                const active = params.models.includes(m)
                return (
                  <button
                    key={m}
                    type="button"
                    onClick={() => toggleModel(m)}
                    aria-pressed={active}
                    className={`px-3 py-1 rounded-full text-xs border cursor-pointer transition ${
                      active
                        ? 'bg-brand text-brand-foreground border-brand'
                        : 'bg-surface-elevated text-body border-[#cfdcd7] hover:bg-surface'
                    }`}
                  >
                    {m}
                  </button>
                )
              })}
            </div>
          )}
        </div>

        {/* Thanh Tab + 3 chỉ số sức khỏe gọn ở góc phải */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line">
          <div className="flex gap-1" role="tablist">
            {TABS.map((t) => (
              <button
                key={t.value}
                type="button"
                role="tab"
                aria-selected={tab === t.value}
                onClick={() => update({ tab: t.value })}
                className={`px-4 py-2 text-sm -mb-px border-b-2 cursor-pointer transition ${
                  tab === t.value
                    ? 'border-brand text-brand font-semibold'
                    : 'border-transparent text-muted hover:text-heading'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2 pb-2">
            <button
              type="button"
              onClick={() => handleJumpToTurns('all')}
              title={s?.avg_steps != null ? `Số bước điều tra TB: ${s.avg_steps}` : 'Xem tất cả lượt chạy'}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs border border-[#cfdcd7] bg-surface-elevated text-body hover:text-heading hover:bg-surface transition cursor-pointer tabular-nums"
            >
              <strong className="font-semibold text-heading">{s ? s.turns.toLocaleString('vi-VN') : '—'}</strong>
              <span>lượt</span>
            </button>

            <button
              type="button"
              onClick={() => handleJumpToTurns('errors')}
              title={s ? `Tỷ lệ thành công: ${formatPercent(s.success_rate)} · Bấm để xem lượt lỗi` : 'Xem lượt lỗi'}
              className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs border transition cursor-pointer tabular-nums ${
                errorHigh
                  ? 'border-red-200 bg-red-50 text-red-700 hover:bg-red-100/70'
                  : 'border-[#cfdcd7] bg-surface-elevated text-body hover:text-heading hover:bg-surface'
              }`}
            >
              <span>Lỗi</span>
              <strong className={`font-semibold ${errorHigh ? 'text-red-700' : 'text-heading'}`}>
                {formatPercent(s?.error_rate)}
              </strong>
            </button>

            <button
              type="button"
              onClick={() => handleJumpToTurns('bad_feedback')}
              title={
                fbTotal > 0
                  ? `Tốt: ${fb?.good_count ?? 0} · Chưa tốt: ${fb?.bad_count ?? 0} · Bấm để xem phản hồi chưa tốt`
                  : 'Chưa có đánh giá trong kỳ'
              }
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs border border-[#cfdcd7] bg-surface-elevated text-body hover:text-heading hover:bg-surface transition cursor-pointer tabular-nums"
            >
              <span>Đánh giá</span>
              <strong className="font-semibold text-heading">
                {fbTotal > 0 ? `${fb?.good_rate ?? 0}% tốt` : '—'}
              </strong>
            </button>
          </div>
        </div>

        {tab === 'overview' && (
          <OverviewTab
            params={params}
            refreshToken={refreshToken}
            summary={summary.data}
            summaryLoading={summary.loading && !summary.data}
            summaryError={summary.error}
            fbSummary={fbSummary.data}
            fbSummaryError={fbSummary.error}
            onJumpToTurns={handleJumpToTurns}
          />
        )}
        {tab === 'turns' && (
          <TurnsTab
            params={params}
            refreshToken={refreshToken}
            turnFilter={turnFilter}
            onTurnFilterChange={(nextFilter) => update({ tab: 'turns', turnFilter: nextFilter })}
            onOpenTurn={setOpenTurnId}
          />
        )}
      </div>

      {openTurnId && <TurnDetailDrawer turnId={openTurnId} onClose={() => setOpenTurnId(null)} />}
    </AdminLayout>
  )
}
