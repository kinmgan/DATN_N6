/** Tab 4 – Lượt chạy: drill-down từng lượt hỏi (chậm nhất / lỗi / tất cả) kèm link Langfuse. */
import { useState } from 'react'
import { ExternalLink } from 'lucide-react'
import type { PerformanceSortField, PerformanceTurnFilter } from '@shared/index'
import { performanceService } from '@/services/performanceService'
import { Badge } from '@/components/ui/primitives'
import { ChartCard, FetchError, LoadingBlock } from '@/components/performance/ui'
import {
  STATUS_LABELS,
  TERMINATION_LABELS,
  formatDateTime,
  formatMs,
} from '@/components/performance/format'
import { buildFilter, paramsKey, type TabProps } from '../filters'
import { useFetch } from '../useFetch'

const PAGE_SIZE = 20

const FILTERS: { value: PerformanceTurnFilter; label: string }[] = [
  { value: 'slowest', label: 'Chậm nhất' },
  { value: 'errors', label: 'Lỗi' },
  { value: 'all', label: 'Tất cả' },
]

const SORTS: { value: PerformanceSortField; label: string }[] = [
  { value: 'total_ms', label: 'Tổng thời gian' },
  { value: 'last_text_ms', label: 'Last text' },
  { value: 'first_text_ms', label: 'First text' },
  { value: 'created_at', label: 'Mới nhất' },
]

interface Props extends TabProps {
  onOpenTurn: (turnId: string) => void
}

function statusBadge(status: string) {
  const variant = status === 'FAILED' ? 'red' : status === 'COMPLETED' ? 'emerald' : 'zinc'
  return <Badge variant={variant}>{STATUS_LABELS[status] ?? status}</Badge>
}

export default function TurnsTab({ params, refreshToken, onOpenTurn }: Props) {
  const baseKey = paramsKey(params, refreshToken)
  const [turnFilter, setTurnFilter] = useState<PerformanceTurnFilter>('slowest')
  const [sort, setSort] = useState<PerformanceSortField>('total_ms')
  const [offset, setOffset] = useState(0)
  const [offsetKey, setOffsetKey] = useState(baseKey)
  if (offsetKey !== baseKey) {
    setOffsetKey(baseKey)
    setOffset(0)
  }

  const list = useFetch(
    () =>
      performanceService.listTurns(buildFilter(params), {
        filter: turnFilter,
        sort,
        offset,
        limit: PAGE_SIZE,
      }),
    `${baseKey}|${turnFilter}|${sort}|${offset}`,
  )
  const total = list.data?.total ?? 0

  return (
    <div className="space-y-4">
      <FetchError message={list.error} />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-lg border border-line overflow-hidden">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              type="button"
              onClick={() => {
                setTurnFilter(f.value)
                setOffset(0)
              }}
              className={`px-3.5 py-1.5 text-sm cursor-pointer transition ${
                turnFilter === f.value ? 'bg-brand text-brand-foreground font-semibold' : 'bg-page text-body hover:bg-surface'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
        <label className="flex items-center gap-2 text-sm text-muted">
          Sắp xếp theo
          <select
            value={sort}
            onChange={(e) => {
              setSort(e.target.value as PerformanceSortField)
              setOffset(0)
            }}
            className="px-2.5 py-1.5 rounded-lg bg-page border border-line text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/30"
          >
            {SORTS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <ChartCard
        title={FILTERS.find((f) => f.value === turnFilter)?.label ?? ''}
        subtitle={`${total.toLocaleString('vi-VN')} lượt trong kỳ. Bấm một dòng để xem chi tiết.`}
        loading={list.loading && !!list.data}
      >
        {list.loading && !list.data ? (
          <LoadingBlock height={160} />
        ) : (list.data?.items.length ?? 0) === 0 ? (
          <p className="text-sm text-muted py-8 text-center">Không có lượt nào khớp bộ lọc.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-muted border-b border-line">
                  <th className="py-2 pr-3 font-medium">Thời gian</th>
                  <th className="py-2 pr-3 font-medium">Câu hỏi</th>
                  <th className="py-2 pr-3 font-medium hidden xl:table-cell">Model</th>
                  <th className="py-2 pr-3 font-medium text-right">TTFT</th>
                  <th className="py-2 pr-3 font-medium text-right">First text</th>
                  <th className="py-2 pr-3 font-medium text-right">Last text</th>
                  <th className="py-2 pr-3 font-medium text-right">Tổng</th>
                  <th className="py-2 pr-3 font-medium text-right">Bước</th>
                  <th className="py-2 pr-3 font-medium">Trạng thái</th>
                  <th className="py-2 font-medium text-right">Langfuse</th>
                </tr>
              </thead>
              <tbody>
                {list.data!.items.map((t) => (
                  <tr
                    key={t.turn_id}
                    onClick={() => onOpenTurn(t.turn_id)}
                    className="border-b border-line last:border-0 hover:bg-page/70 cursor-pointer"
                  >
                    <td className="py-2.5 pr-3 whitespace-nowrap text-muted">{formatDateTime(t.created_at)}</td>
                    <td className="py-2.5 pr-3 max-w-[22rem]">
                      <span className="line-clamp-1 text-heading" title={t.user_query}>
                        {t.user_query}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 hidden xl:table-cell text-muted whitespace-nowrap">{t.model_name ?? '—'}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{formatMs(t.ttft_ms)}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{formatMs(t.first_text_ms)}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{formatMs(t.last_text_ms)}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums font-semibold text-heading">{formatMs(t.total_ms)}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-muted">{t.steps ?? '—'}</td>
                    <td className="py-2.5 pr-3">
                      <div className="flex flex-col gap-1 items-start">
                        {statusBadge(t.status)}
                        {t.termination_reason && t.termination_reason !== 'GOAL_REACHED' && (
                          <span className="text-[11px] text-muted">
                            {TERMINATION_LABELS[t.termination_reason] ?? t.termination_reason}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 text-right" onClick={(e) => e.stopPropagation()}>
                      {t.langfuse_url ? (
                        <a
                          href={t.langfuse_url}
                          target="_blank"
                          rel="noreferrer"
                          title="Mở trace trong Langfuse"
                          className="inline-flex items-center text-brand hover:text-heading"
                        >
                          <ExternalLink className="w-4 h-4" />
                        </a>
                      ) : (
                        <span className="text-silver">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
                className="px-3 py-1 rounded-md border border-line bg-page disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                Trước
              </button>
              <button
                type="button"
                disabled={offset + PAGE_SIZE >= total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
                className="px-3 py-1 rounded-md border border-line bg-page disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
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
