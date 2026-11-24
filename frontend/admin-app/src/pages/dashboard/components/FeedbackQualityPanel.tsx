/**
 * FeedbackQualityPanel — Chất lượng phản hồi AI từ đánh giá của Chuyên viên.
 * Gộp 1 card gọn: tỉ lệ Tốt/Chưa tốt, top mã lỗi và phản hồi chưa tốt gần nhất.
 */
import type { FeedbackSummary } from '@shared/index'
import { CheckCircle, MessageSquareWarning, ThumbsDown, ThumbsUp } from 'lucide-react'

const REASON_LABELS: Record<string, string> = {
  WRONG_CITATION: 'Trích dẫn sai nguồn / sai trang',
  HALLUCINATED_EVIDENCE: 'Bịa đặt bằng chứng / số liệu (Hallucination)',
  MISSING_EVIDENCE: 'Bỏ sót tài liệu / bằng chứng quan trọng',
  OUTDATED_SOURCE: 'Sử dụng văn bản / dữ liệu đã hết hiệu lực',
  CALCULATION_ERROR: 'Sai sót trong tính toán chỉ số tài chính',
  WRONG_SCOPE_AGGREGATION: 'Gộp nhầm phạm vi kỳ báo cáo / đơn vị',
  UNJUSTIFIED_REASONING: 'Lập luận thiếu căn cứ thuyết phục',
  POLICY_VIOLATION: 'Áp dụng sai quy định / chính sách tín dụng',
  CONTRADICTORY_CONCLUSION: 'Kết luận mâu thuẫn với bằng chứng trích xuất',
  OTHER: 'Nguyên nhân khác',
}

interface FeedbackQualityPanelProps {
  data: FeedbackSummary | null
  loading: boolean
}

function formatTime(iso: string) {
  try {
    return new Date(iso).toLocaleString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

export function FeedbackQualityPanel({ data, loading }: FeedbackQualityPanelProps) {
  const total = data?.total ?? 0
  const goodCount = data?.good_count ?? 0
  const badCount = data?.bad_count ?? 0
  const goodRate = data?.good_rate ?? 0
  const badRate = total > 0 ? Number((100 - goodRate).toFixed(1)) : 0
  const topReasons = data?.top_reasons ?? []
  const recentBad = data?.recent_bad ?? []
  const maxReasonCount = topReasons[0]?.count ?? 1

  const rateColor =
    total === 0
      ? 'text-muted'
      : goodRate >= 80
        ? 'text-green-600'
        : goodRate >= 60
          ? 'text-yellow-600'
          : 'text-red-600'

  return (
    <div className="bg-white border border-slate-200/80 shadow-sm rounded-xl p-4 flex flex-col gap-3 h-full min-h-0">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MessageSquareWarning className="w-4 h-4 text-blue-600" />
          <h3 className="font-semibold font-heading text-heading text-sm">Chất lượng phản hồi AI</h3>
        </div>
        {!loading && <span className="text-xs text-muted">{total.toLocaleString()} lượt đánh giá</span>}
      </div>

      {loading ? (
        <div className="space-y-3 animate-pulse">
          <div className="h-10 bg-slate-100 rounded-lg" />
          <div className="h-2 bg-slate-100 rounded-full" />
          <div className="h-16 bg-slate-100 rounded" />
        </div>
      ) : total === 0 ? (
        <div className="py-6 text-center text-sm text-muted">
          Chưa có đánh giá nào từ chuyên viên thẩm định.
        </div>
      ) : (
        <div className="flex-1 min-h-0 overflow-y-auto space-y-3">
          {/* Tỉ lệ Tốt / Chưa tốt */}
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-baseline gap-2">
                <span className={`text-2xl font-bold font-heading leading-none ${rateColor}`}>{goodRate}%</span>
                <span className="text-[11px] text-muted">đánh giá Tốt</span>
              </div>
              <div className="flex items-center gap-1.5 text-[11px] font-medium">
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-green-50 text-green-700 border border-green-200">
                  <ThumbsUp className="w-3 h-3" />
                  {goodCount.toLocaleString()}
                </span>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-red-50 text-red-700 border border-red-200">
                  <ThumbsDown className="w-3 h-3" />
                  {badCount.toLocaleString()} ({badRate}%)
                </span>
              </div>
            </div>
            <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden flex">
              {goodCount > 0 && (
                <div className="h-full bg-green-500" style={{ width: `${goodRate}%` }} title={`Tốt: ${goodCount} (${goodRate}%)`} />
              )}
              {badCount > 0 && (
                <div className="h-full bg-red-500" style={{ width: `${badRate}%` }} title={`Chưa tốt: ${badCount} (${badRate}%)`} />
              )}
            </div>
          </div>

          {/* Top mã lỗi */}
          <div className="pt-2 border-t border-slate-100 space-y-1.5">
            <div className="text-[11px] font-semibold text-muted uppercase tracking-wide">Mã lỗi nhiều nhất</div>
            {topReasons.length === 0 ? (
              <div className="flex items-center gap-2 text-xs text-green-700">
                <CheckCircle className="w-3.5 h-3.5 shrink-0" />
                Chưa ghi nhận mã lỗi nào
              </div>
            ) : (
              <ul className="space-y-1.5">
                {topReasons.slice(0, 3).map((item, idx) => {
                  const widthPct = Math.max(8, Math.round((item.count / maxReasonCount) * 100))
                  const label = REASON_LABELS[item.reason] ?? item.reason
                  return (
                    <li key={item.reason}>
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="text-heading truncate" title={label}>{label}</span>
                        <span className="text-red-600 font-semibold shrink-0">{item.count}</span>
                      </div>
                      <div className="h-1 bg-slate-100 rounded-full overflow-hidden mt-0.5">
                        <div
                          className={`h-full rounded-full ${idx === 0 ? 'bg-red-500' : 'bg-red-400/80'}`}
                          style={{ width: `${widthPct}%` }}
                        />
                      </div>
                    </li>
                  )
                })}
              </ul>
            )}
          </div>

          {/* Phản hồi chưa tốt gần nhất */}
          {recentBad.length > 0 && (
            <div className="pt-2 border-t border-slate-100 space-y-1">
              <div className="text-[11px] font-semibold text-muted uppercase tracking-wide">
                Chưa tốt gần nhất
              </div>
              {recentBad.slice(0, 2).map((fb) => (
                <div key={fb.feedback_id} className="text-xs">
                  <div className="flex justify-between gap-2">
                    <span className="font-semibold text-heading">{fb.username}</span>
                    <span className="text-muted shrink-0">{formatTime(fb.created_at)}</span>
                  </div>
                  <p className="text-body line-clamp-1" title={fb.user_query}>
                    &ldquo;{fb.user_query}&rdquo;
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
