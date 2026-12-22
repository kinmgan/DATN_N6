/**
 * Tab 2 – Lượt chạy: 1 nơi tra cứu chi tiết duy nhất cho tất cả lượt hỏi:
 *   Chậm nhất · Lỗi · Đánh giá chưa tốt · Tất cả
 * Bấm một dòng / phản hồi để mở TurnDetailDrawer hoặc nhảy thẳng sang Langfuse.
 */
import { useState } from 'react'
import { ExternalLink } from 'lucide-react'
import type { PerformanceSortField, PerformanceTurnFilter } from '@shared/index'
import { performanceService } from '@/services/performanceService'
import { Badge } from '@/components/ui/primitives'
import { ChartCard, FetchError, LoadingBlock } from '@/components/performance/ui'
import {
  REASON_LABELS,
  STATUS_LABELS,
  TERMINATION_LABELS,
  formatDateTime,
  formatMs,
} from '@/components/performance/format'
import {
  TURN_QUICK_FILTERS,
  buildFilter,
  paramsKey,
  type TabProps,
  type TurnQuickFilter,
} from '../filters'
import { useFetch } from '../useFetch'

const TURNS_PAGE_SIZE = 20
const FEEDBACK_PAGE_SIZE = 10

const SORTS: { value: PerformanceSortField; label: string }[] = [
  { value: 'total_ms', label: 'Tổng thời gian' },
  { value: 'last_text_ms', label: 'Last text' },
  { value: 'first_text_ms', label: 'First text' },
  { value: 'created_at', label: 'Mới nhất' },
]

interface Props extends TabProps {
  turnFilter: TurnQuickFilter
  onTurnFilterChange: (next: TurnQuickFilter) => void
  onOpenTurn: (turnId: string) => void
}

function statusBadge(status: string) {
  const variant = status === 'FAILED' ? 'red' : status === 'COMPLETED' ? 'emerald' : 'zinc'
  return <Badge variant={variant}>{STATUS_LABELS[status] ?? status}</Badge>
}

export default function TurnsTab({
  params,
  refreshToken,
  turnFilter,
  onTurnFilterChange,
  onOpenTurn,
}: Props) {
  const baseKey = paramsKey(params, refreshToken)
  const [sort, setSort] = useState<PerformanceSortField>('total_ms')
  const [offset, setOffset] = useState(0)
  const resetKey = `${baseKey}|${turnFilter}`
  const [prevResetKey, setPrevResetKey] = useState(resetKey)
  if (prevResetKey !== resetKey) {
    setPrevResetKey(resetKey)
    setOffset(0)
  }

  const isBadFeedback = turnFilter === 'bad_feedback'

  const turnsList = useFetch(
    () =>
      isBadFeedback
        ? Promise.resolve(null)
        : performanceService.listTurns(buildFilter(params), {
            filter: turnFilter as PerformanceTurnFilter,
            sort,
            offset,
            limit: TURNS_PAGE_SIZE,
          }),
    isBadFeedback ? 'skip-turns' : `${baseKey}|${turnFilter}|${sort}|${offset}`,
  )

  const feedbackList = useFetch(
    () =>
      isBadFeedback
        ? performanceService.listFeedback(buildFilter(params), {
            rating: 'BAD',
            offset,
            limit: FEEDBACK_PAGE_SIZE,
          })
        : Promise.resolve(null),
    isBadFeedback ? `${baseKey}|bad|${offset}` : 'skip-feedback',
  )

  const pageSize = isBadFeedback ? FEEDBACK_PAGE_SIZE : TURNS_PAGE_SIZE
  const total = isBadFeedback ? (feedbackList.data?.total ?? 0) : (turnsList.data?.total ?? 0)
  const activeError = isBadFeedback ? feedbackList.error : turnsList.error
  const activeTitle = TURN_QUICK_FILTERS.find((f) => f.value === turnFilter)?.label ?? 'Lượt chạy'

  return (
    <div className="space-y-5">
      <FetchError message={activeError} />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex flex-wrap rounded-full border border-[#cfdcd7] bg-surface-elevated p-0.5 shadow-2xs">
          {TURN_QUICK_FILTERS.map((f) => (
            <button
              key={f.value}
              type="button"
              onClick={() => onTurnFilterChange(f.value)}
              className={`px-3.5 py-1.5 rounded-full text-xs cursor-pointer transition ${
                turnFilter === f.value ? 'bg-brand text-brand-foreground font-semibold' : 'text-body hover:text-heading'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>

        {!isBadFeedback && (
          <label className="flex items-center gap-2 text-sm text-muted">
            Sắp xếp theo
            <select
              value={sort}
              onChange={(e) => {
                setSort(e.target.value as PerformanceSortField)
                setOffset(0)
              }}
              className="px-4 py-1.5 rounded-full bg-surface-elevated border border-[#cfdcd7] text-sm text-heading shadow-2xs focus:outline-none focus:ring-2 focus:ring-brand/15 cursor-pointer"
            >
              {SORTS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {isBadFeedback ? (
        <ChartCard
          title={activeTitle}
          subtitle={`${total.toLocaleString('vi-VN')} phản hồi chưa tốt trong kỳ. Bấm "Xem số đo của lượt" để đối chiếu chi tiết.`}
          loading={feedbackList.loading && !!feedbackList.data}
        >
          {feedbackList.loading && !feedbackList.data ? (
            <LoadingBlock height={140} />
          ) : (feedbackList.data?.items.length ?? 0) === 0 ? (
            <p className="text-sm text-muted py-8 text-center">
              Không có phản hồi chưa tốt nào trong khoảng thời gian này.
            </p>
          ) : (
            <ul className="divide-y divide-line">
              {feedbackList.data!.items.map((fb) => (
                <li key={fb.feedback_id} className="py-3 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between gap-3 text-xs">
                    <span className="font-semibold text-heading">{fb.username}</span>
                    <span className="text-muted">{formatDateTime(fb.created_at)}</span>
                  </div>
                  <p className="text-sm text-body line-clamp-2">&ldquo;{fb.user_query}&rdquo;</p>
                  {fb.reasons.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {fb.reasons.map((r) => (
                        <span
                          key={r}
                          className="px-2 py-0.5 rounded-full text-[11px] bg-red-50 text-red-700 border border-red-200"
                        >
                          {REASON_LABELS[r] ?? r}
                        </span>
                      ))}
                    </div>
                  )}
                  {fb.comment && <p className="text-xs text-muted italic">{fb.comment}</p>}
                  <div className="flex items-center gap-3 text-xs pt-0.5">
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

          {total > pageSize && (
            <PaginationBar offset={offset} pageSize={pageSize} total={total} onChange={setOffset} />
          )}
        </ChartCard>
      ) : (
        <ChartCard
          title={activeTitle}
          subtitle={`${total.toLocaleString('vi-VN')} lượt trong kỳ. Bấm một dòng để xem chi tiết.`}
          loading={turnsList.loading && !!turnsList.data}
        >
          {turnsList.loading && !turnsList.data ? (
            <LoadingBlock height={160} />
          ) : (turnsList.data?.items.length ?? 0) === 0 ? (
            <p className="text-sm text-muted py-8 text-center">Không có lượt nào khớp bộ lọc.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs text-heading bg-[#eef5f2] [&>th:first-child]:rounded-l-lg [&>th:last-child]:rounded-r-lg">
                    <th className="py-2.5 pr-3 first:pl-3 font-semibold">Thời gian</th>
                    <th className="py-2.5 pr-3 first:pl-3 font-semibold">Câu hỏi</th>
                    <th className="py-2.5 pr-3 first:pl-3 font-semibold hidden xl:table-cell">Model</th>
                    <th className="py-2.5 pr-3 first:pl-3 font-semibold text-right">TTFT</th>
                    <th className="py-2.5 pr-3 first:pl-3 font-semibold text-right">First text</th>
                    <th className="py-2.5 pr-3 first:pl-3 font-semibold text-right">Last text</th>
                    <th className="py-2.5 pr-3 first:pl-3 font-semibold text-right">Tổng</th>
                    <th className="py-2.5 pr-3 first:pl-3 font-semibold text-right">Bước</th>
                    <th className="py-2.5 pr-3 first:pl-3 font-semibold">Trạng thái</th>
                    <th className="py-2.5 px-3 font-semibold text-right">Langfuse</th>
                  </tr>
                </thead>
                <tbody>
                  {turnsList.data!.items.map((t) => (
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
                      <td className="py-2.5 pr-3 hidden xl:table-cell text-muted whitespace-nowrap">
                        {t.model_name ?? '—'}
                      </td>
                      <td className="py-2.5 pr-3 text-right tabular-nums">{formatMs(t.ttft_ms)}</td>
                      <td className="py-2.5 pr-3 text-right tabular-nums">{formatMs(t.first_text_ms)}</td>
                      <td className="py-2.5 pr-3 text-right tabular-nums">{formatMs(t.last_text_ms)}</td>
                      <td className="py-2.5 pr-3 text-right tabular-nums font-semibold text-heading">
                        {formatMs(t.total_ms)}
                      </td>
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

          {total > pageSize && (
            <PaginationBar offset={offset} pageSize={pageSize} total={total} onChange={setOffset} />
          )}
        </ChartCard>
      )}
    </div>
  )
}

function PaginationBar({
  offset,
  pageSize,
  total,
  onChange,
}: {
  offset: number
  pageSize: number
  total: number
  onChange: (nextOffset: number) => void
}) {
  return (
    <div className="flex items-center justify-between pt-3 mt-1 border-t border-line text-xs text-muted">
      <span>
        {offset + 1}–{Math.min(offset + pageSize, total)} / {total}
      </span>
      <div className="flex gap-2">
        <button
          type="button"
          disabled={offset <= 0}
          onClick={() => onChange(Math.max(0, offset - pageSize))}
          className="px-3.5 py-1 rounded-full border border-[#cfdcd7] bg-surface-elevated hover:bg-surface disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
        >
          Trước
        </button>
        <button
          type="button"
          disabled={offset + pageSize >= total}
          onClick={() => onChange(offset + pageSize)}
          className="px-3.5 py-1 rounded-full border border-[#cfdcd7] bg-surface-elevated hover:bg-surface disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
        >
          Sau
        </button>
      </div>
    </div>
  )
}
