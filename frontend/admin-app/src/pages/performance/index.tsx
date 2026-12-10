/**
 * Trang Hiệu năng AI — /performance (Admin)
 *
 * Bộ lọc chung (khoảng thời gian, model, nguồn lượt) + 4 tab: Độ trễ · Lỗi · Phản hồi · Lượt chạy.
 * Bộ lọc và tab đang chọn lưu trên URL (?range=7d&origin=CHAT&models=...&tab=latency) để chia sẻ / tải lại.
 * Số liệu tính theo lượt hỏi (turn_metrics); chi tiết từng bước LLM xem ở Langfuse.
 */
import { useCallback, useState } from 'react'
import { useSearchParams } from 'react-router'
import { RefreshCw } from 'lucide-react'
import type { PerformanceOrigin } from '@shared/index'
import { AdminLayout } from '@/components/layout/AdminLayout'
import { TurnDetailDrawer } from '@/components/performance/TurnDetailDrawer'
import { performanceService } from '@/services/performanceService'
import {
  DEFAULT_PARAMS,
  ORIGIN_OPTIONS,
  RANGE_OPTIONS,
  buildFilter,
  type PerformanceParams,
  type RangeKey,
} from './filters'
import { useFetch } from './useFetch'
import ErrorsTab from './tabs/ErrorsTab'
import FeedbackTab from './tabs/FeedbackTab'
import LatencyTab from './tabs/LatencyTab'
import TurnsTab from './tabs/TurnsTab'

type TabKey = 'latency' | 'errors' | 'feedback' | 'turns'

const TABS: { value: TabKey; label: string }[] = [
  { value: 'latency', label: 'Độ trễ' },
  { value: 'errors', label: 'Lỗi' },
  { value: 'feedback', label: 'Phản hồi' },
  { value: 'turns', label: 'Lượt chạy' },
]

function parseParams(sp: URLSearchParams): { params: PerformanceParams; tab: TabKey } {
  const range = RANGE_OPTIONS.some((r) => r.value === sp.get('range'))
    ? (sp.get('range') as RangeKey)
    : DEFAULT_PARAMS.range
  const origin = ORIGIN_OPTIONS.some((o) => o.value === sp.get('origin'))
    ? (sp.get('origin') as PerformanceOrigin)
    : DEFAULT_PARAMS.origin
  const models = (sp.get('models') ?? '').split(',').filter(Boolean)
  const tab = TABS.some((t) => t.value === sp.get('tab')) ? (sp.get('tab') as TabKey) : 'latency'
  return { params: { range, origin, models }, tab }
}

export default function PerformancePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { params, tab } = parseParams(searchParams)
  const [refreshToken, setRefreshToken] = useState(0)
  const [openTurnId, setOpenTurnId] = useState<string | null>(null)

  const update = useCallback(
    (patch: Partial<PerformanceParams> & { tab?: TabKey }) => {
      const next = { ...parseParams(searchParams).params, ...patch }
      const nextTab = patch.tab ?? parseParams(searchParams).tab
      const sp = new URLSearchParams()
      if (next.range !== DEFAULT_PARAMS.range) sp.set('range', next.range)
      if (next.origin !== DEFAULT_PARAMS.origin) sp.set('origin', next.origin)
      if (next.models.length) sp.set('models', next.models.join(','))
      if (nextTab !== 'latency') sp.set('tab', nextTab)
      setSearchParams(sp, { replace: true })
    },
    [searchParams, setSearchParams],
  )

  // Danh sách model có số đo trong kỳ (không lọc theo chính nó) cho các chip lọc
  const models = useFetch(
    () => performanceService.listModels(buildFilter({ ...params, models: [] })),
    `${params.range}|${params.origin}|${refreshToken}`,
  )

  const toggleModel = (name: string) =>
    update({ models: params.models.includes(name) ? params.models.filter((m) => m !== name) : [...params.models, name] })

  const tabProps = { params, refreshToken }

  return (
    <AdminLayout>
      <div className="max-w-7xl mx-auto space-y-5">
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
        <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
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

        {/* Tab */}
        <div className="flex gap-1 border-b border-line" role="tablist">
          {TABS.map((t) => (
            <button
              key={t.value}
              type="button"
              role="tab"
              aria-selected={tab === t.value}
              onClick={() => update({ tab: t.value })}
              className={`px-4 py-2.5 text-sm -mb-px border-b-2 cursor-pointer transition ${
                tab === t.value
                  ? 'border-brand text-brand font-semibold'
                  : 'border-transparent text-muted hover:text-heading'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {tab === 'latency' && <LatencyTab {...tabProps} />}
        {tab === 'errors' && <ErrorsTab {...tabProps} />}
        {tab === 'feedback' && <FeedbackTab {...tabProps} onOpenTurn={setOpenTurnId} />}
        {tab === 'turns' && <TurnsTab {...tabProps} onOpenTurn={setOpenTurnId} />}
      </div>

      {openTurnId && <TurnDetailDrawer turnId={openTurnId} onClose={() => setOpenTurnId(null)} />}
    </AdminLayout>
  )
}
