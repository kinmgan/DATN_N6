/** Định dạng số đo hiệu năng (mili-giây) và nhãn hiển thị cho trang Hiệu năng AI. */

import type { PerformanceBucket, PerformanceDiagnosis } from '@shared/index'

/** `850 ms`, `12,3 s`, `1 ph 05 s`; `—` khi không có số. */
export function formatMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || Number.isNaN(ms)) return '—'
  if (ms < 1000) return `${Math.round(ms)} ms`
  const seconds = ms / 1000
  if (seconds < 60) return `${seconds.toLocaleString('vi-VN', { maximumFractionDigits: 1 })} s`
  const minutes = Math.floor(seconds / 60)
  const rest = Math.round(seconds - minutes * 60)
  return `${minutes} ph ${String(rest).padStart(2, '0')} s`
}

export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `${value.toLocaleString('vi-VN', { maximumFractionDigits: 1 })}%`
}

export function formatDateTime(iso: string): string {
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

/** Nhãn trục thời gian: theo giờ `dd/MM HH:00`, theo ngày `dd/MM`. */
export function formatBucket(iso: string, bucket: PerformanceBucket): string {
  const d = new Date(iso)
  const day = d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })
  if (bucket === 'day') return day
  return `${day} ${String(d.getHours()).padStart(2, '0')}:00`
}

export const STATUS_LABELS: Record<string, string> = {
  COMPLETED: 'Hoàn thành',
  FAILED: 'Lỗi',
  CANCELED: 'Đã hủy',
  OUT_OF_SCOPE: 'Ngoài phạm vi',
  PROCESSING: 'Đang xử lý',
  RECEIVED: 'Đã nhận',
}

export const TERMINATION_LABELS: Record<string, string> = {
  GOAL_REACHED: 'Hoàn thành mục tiêu',
  ANSWERED_FROM_CONTEXT: 'Trả lời từ ngữ cảnh',
  MAX_STEPS_EXCEEDED: 'Vượt số bước tối đa',
  USER_ABORTED: 'Người dùng dừng',
  TIMEOUT: 'Quá thời gian',
  EXTERNAL_SOURCE_ERROR: 'Lỗi nguồn ngoài',
  INSUFFICIENT_EVIDENCE: 'Thiếu bằng chứng',
  SYSTEM_CRASH: 'Lỗi hệ thống',
}

/** Màu theo lý do dừng: nhóm bình thường trung tính, nhóm có vấn đề dùng màu cảnh báo. */
export const TERMINATION_COLORS: Record<string, string> = {
  GOAL_REACHED: '#1e2530',
  ANSWERED_FROM_CONTEXT: '#697586',
  USER_ABORTED: '#9aa4b2',
  INSUFFICIENT_EVIDENCE: '#c5a55a',
  MAX_STEPS_EXCEEDED: '#cfa072',
  TIMEOUT: '#d97706',
  EXTERNAL_SOURCE_ERROR: '#b45309',
  SYSTEM_CRASH: '#dc2626',
}

export const DIAGNOSIS_TEXT: Record<PerformanceDiagnosis, string> = {
  THINKING: 'Chậm chủ yếu do mô hình suy luận (thinking) lâu trước khi sinh chữ.',
  GENERATING: 'Chậm chủ yếu do mô hình sinh câu trả lời dài (từ chữ đầu đến chữ cuối).',
  TOOL: 'Chậm chủ yếu do công cụ / truy hồi dữ liệu (nguồn ngoài, tìm kiếm).',
  OTHER: 'Chậm chủ yếu ở các bước ngoài mô hình và công cụ (phân loại ý định, cơ sở dữ liệu, mạng).',
}

/** Màu các mốc / thành phần thời gian dùng chung cho biểu đồ. */
export const CHART_COLORS = {
  ttft: '#9aa4b2',
  firstText: '#c5a55a',
  lastText: '#1e2530',
  thinking: '#c5a55a',
  generating: '#1e2530',
  tool: '#9aa4b2',
  good: '#16a34a',
  bad: '#dc2626',
  grid: '#e3e7ed',
  axis: '#697586',
} as const

/** Mã lý do của đánh giá "Chưa tốt" (FeedbackReason) -> nhãn tiếng Việt. */
export const REASON_LABELS: Record<string, string> = {
  WRONG_CITATION: 'Trích dẫn sai nguồn / sai trang',
  HALLUCINATED_EVIDENCE: 'Bịa đặt bằng chứng / số liệu',
  MISSING_EVIDENCE: 'Bỏ sót tài liệu / bằng chứng quan trọng',
  OUTDATED_SOURCE: 'Sử dụng văn bản / dữ liệu đã hết hiệu lực',
  CALCULATION_ERROR: 'Sai sót trong tính toán chỉ số tài chính',
  WRONG_SCOPE_AGGREGATION: 'Gộp nhầm phạm vi kỳ báo cáo / đơn vị',
  UNJUSTIFIED_REASONING: 'Lập luận thiếu căn cứ thuyết phục',
  POLICY_VIOLATION: 'Áp dụng sai quy định / chính sách tín dụng',
  CONTRADICTORY_CONCLUSION: 'Kết luận mâu thuẫn với bằng chứng trích xuất',
  OTHER: 'Nguyên nhân khác',
}

