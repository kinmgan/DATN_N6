/**
 * FeedbackQualityPanel — Thống kê chất lượng phản hồi AI từ đánh giá của Chuyên viên.
 * - Card trái: Tỉ lệ Tốt / Chưa tốt (Pass/Fail) + Top mã lỗi phổ biến nhất
 * - Card phải: Danh sách phản hồi "Chưa tốt" gần nhất kèm mã lỗi & ghi chú
 */
import type { FeedbackSummary } from '@shared/index'
import { AlertCircle, CheckCircle, MessageSquareWarning, ThumbsDown, ThumbsUp } from 'lucide-react'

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
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      {/* Card trái — Tỉ lệ Tốt / Chưa tốt & Top mã lỗi */}
      <div className="bg-surface border border-line rounded-xl p-5 space-y-5">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <MessageSquareWarning className="w-4 h-4 text-brand" />
            <h3 className="font-semibold font-heading text-heading text-sm">
              Tỉ lệ đánh giá &amp; Mã lỗi phổ biến
            </h3>
          </div>
          {!loading && (
            <span className="text-xs text-muted">{total.toLocaleString()} lượt đánh giá</span>
          )}
        </div>

        {loading ? (
          <div className="space-y-3 animate-pulse">
            <div className="h-12 bg-line rounded-lg" />
            <div className="h-3 bg-line rounded-full" />
            <div className="space-y-2 pt-2">
              <div className="h-6 bg-line rounded" />
              <div className="h-6 bg-line rounded" />
              <div className="h-6 bg-line rounded" />
            </div>
          </div>
        ) : total === 0 ? (
          <div className="py-8 text-center text-sm text-muted">
            Chưa có đánh giá nào từ chuyên viên thẩm định.
          </div>
        ) : (
          <>
            {/* Khối tỉ lệ Pass / Fail */}
            <div className="space-y-2.5">
              <div className="flex items-end justify-between gap-3 flex-wrap">
                <div>
                  <div className={`text-3xl font-bold font-heading leading-none ${rateColor}`}>
                    {goodRate}%
                  </div>
                  <div className="text-xs text-muted mt-1">Tỉ lệ phản hồi được đánh giá Tốt</div>
                </div>
                <div className="flex items-center gap-2 text-xs font-medium">
                  <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-green-50 text-green-700 border border-green-200">
                    <ThumbsUp className="w-3.5 h-3.5" />
                    Tốt: {goodCount.toLocaleString()}
                  </span>
                  <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-red-50 text-red-700 border border-red-200">
                    <ThumbsDown className="w-3.5 h-3.5" />
                    Chưa tốt: {badCount.toLocaleString()} ({badRate}%)
                  </span>
                </div>
              </div>

              {/* Thanh 2 màu Pass / Fail */}
              <div className="h-2.5 w-full bg-line rounded-full overflow-hidden flex">
                {goodCount > 0 && (
                  <div
                    className="h-full bg-green-500 transition-all"
                    style={{ width: `${goodRate}%` }}
                    title={`Tốt: ${goodCount} (${goodRate}%)`}
                  />
                )}
                {badCount > 0 && (
                  <div
                    className="h-full bg-red-500 transition-all"
                    style={{ width: `${badRate}%` }}
                    title={`Chưa tốt: ${badCount} (${badRate}%)`}
                  />
                )}
              </div>
            </div>

            {/* Khối Top mã lỗi */}
            <div className="pt-3 border-t border-line space-y-2.5">
              <div className="text-xs font-semibold text-heading">
                Mã lỗi bị báo cáo nhiều nhất
              </div>
              {topReasons.length === 0 ? (
                <div className="flex items-center gap-2 text-xs text-green-700 bg-green-50 border border-green-200 rounded-lg px-3 py-2">
                  <CheckCircle className="w-4 h-4 shrink-0" />
                  <span>Chưa ghi nhận mã lỗi nào</span>
                </div>
              ) : (
                <ul className="space-y-2">
                  {topReasons.slice(0, 5).map((item, idx) => {
                    const widthPct = Math.max(8, Math.round((item.count / maxReasonCount) * 100))
                    const label = REASON_LABELS[item.reason] ?? item.reason
                    return (
                      <li key={item.reason} className="space-y-1">
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <div className="flex items-center gap-1.5 min-w-0">
                            {idx === 0 && (
                              <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded bg-red-100 text-red-700 shrink-0">
                                Top 1
                              </span>
                            )}
                            <span className="text-heading font-medium truncate" title={label}>
                              {label}
                            </span>
                          </div>
                          <span className="text-red-600 font-semibold shrink-0">
                            {item.count} lần
                          </span>
                        </div>
                        <div className="h-1.5 bg-line rounded-full overflow-hidden">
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
          </>
        )}
      </div>

      {/* Card phải — Đánh giá Chưa tốt gần nhất */}
      <div className="bg-surface border border-line rounded-xl p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-red-500" />
            <h3 className="font-semibold font-heading text-heading text-sm">
              Phản hồi chưa tốt gần nhất
            </h3>
          </div>
          {!loading && badCount > 0 && (
            <span className="text-xs text-red-600 font-medium">{badCount} tổng cộng</span>
          )}
        </div>

        {loading ? (
          <div className="space-y-2 animate-pulse">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="h-14 bg-line rounded-lg" />
            ))}
          </div>
        ) : recentBad.length === 0 ? (
          <div className="flex items-center gap-2 px-3 py-3 rounded-lg bg-green-50 border border-green-200 text-green-700 text-sm">
            <CheckCircle className="w-4 h-4 shrink-0" />
            <span>Chưa có phản hồi chưa tốt nào được báo cáo</span>
          </div>
        ) : (
          <ul className="divide-y divide-line">
            {recentBad.map((fb) => (
              <li key={fb.feedback_id} className="py-2.5 first:pt-0 last:pb-0 space-y-1.5">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-heading">{fb.username}</span>
                  <span className="text-muted shrink-0">{formatTime(fb.created_at)}</span>
                </div>
                <p className="text-xs text-body line-clamp-1" title={fb.user_query}>
                  &ldquo;{fb.user_query}&rdquo;
                </p>
                {fb.reasons.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {fb.reasons.map((code) => (
                      <span
                        key={code}
                        className="text-[11px] px-2 py-0.5 rounded-full bg-red-50 text-red-700 border border-red-200 font-medium"
                      >
                        {REASON_LABELS[code] ?? code}
                      </span>
                    ))}
                  </div>
                )}
                {fb.comment && (
                  <p className="text-xs text-muted italic line-clamp-2">
                    Ghi chú: {fb.comment}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
