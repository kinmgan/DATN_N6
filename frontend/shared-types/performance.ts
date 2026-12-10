/**
 * Trang "Hiệu năng AI" (Admin) — khớp DTO backend `app/modules/audit/dtos/performance.py`.
 * Mọi mốc thời gian tính bằng mili-giây, gốc = lúc nhận yêu cầu của lượt hỏi.
 */

export type PerformanceOrigin = 'CHAT' | 'APPRAISAL' | 'ALL'
export type PerformanceBucket = 'hour' | 'day'
export type PerformanceDiagnosis = 'THINKING' | 'GENERATING' | 'TOOL' | 'OTHER'
export type PerformanceTurnFilter = 'slowest' | 'errors' | 'all'
export type PerformanceSortField = 'total_ms' | 'last_text_ms' | 'first_text_ms' | 'created_at'

export interface PerformanceFilter {
  since?: string // ISO 8601 (UTC)
  until?: string
  models?: string[]
  origin?: PerformanceOrigin
}

/** Percentile (ms). `count` = số lượt có mốc đó; các p* là null khi không có mẫu. */
export interface Percentiles {
  p50: number | null
  p95: number | null
  p99: number | null
  count: number
}

export interface LatencyBreakdown {
  thinking_ms: number
  generating_ms: number
  tool_ms: number
  other_ms: number
}

export interface PerformanceSummary {
  turns: number
  since: string
  until: string
  ttft: Percentiles
  first_text: Percentiles
  last_text: Percentiles
  total: Percentiles
  avg_steps: number | null
  breakdown: LatencyBreakdown
  by_status: Record<string, number>
  success_rate: number | null
  error_rate: number | null
  diagnosis: PerformanceDiagnosis | null
}

export interface TimeseriesPoint {
  bucket_start: string
  turns: number
  failed: number
  ttft_p95: number | null
  first_text_p95: number | null
  last_text_p95: number | null
  total_p95: number | null
  thinking_ms: number
  generating_ms: number
  tool_ms: number
}

export interface PerformanceTimeseries {
  bucket: PerformanceBucket
  items: TimeseriesPoint[]
}

export interface ReasonCount {
  reason: string
  count: number
}

export interface ExternalSourceError {
  system_code: string
  calls: number
  failed: number
  timeout: number
  error_rate: number
}

export interface ErrorSeriesPoint {
  bucket_start: string
  total: number
  by_reason: Record<string, number>
}

export interface PerformanceErrors {
  by_status: Record<string, number>
  by_termination: ReasonCount[]
  external_sources: ExternalSourceError[]
  bucket: PerformanceBucket
  series: ErrorSeriesPoint[]
}

export interface TurnPerformanceItem {
  turn_id: string
  run_id: string | null
  created_at: string
  user_query: string
  origin: string
  model_name: string | null
  status: string
  termination_reason: string | null
  steps: number | null
  ttft_ms: number | null
  first_text_ms: number | null
  last_text_ms: number | null
  total_ms: number
  langfuse_url: string | null
}

export interface TurnPerformanceList {
  items: TurnPerformanceItem[]
  total: number
  offset: number
  limit: number
}

export interface TurnFeedback {
  rating: string
  reasons: string[]
  comment: string | null
  username: string
  created_at: string
}

export interface TurnPerformanceDetail extends TurnPerformanceItem {
  thinking_ms: number | null
  generating_ms: number | null
  tool_ms: number
  llm_calls: number
  tool_calls: number
  workspace_id: string | null
  feedbacks: TurnFeedback[]
}

export interface FeedbackTrendPoint {
  bucket_start: string
  good: number
  bad: number
  good_rate: number | null
}

export interface FeedbackTrend {
  bucket: PerformanceBucket
  items: FeedbackTrendPoint[]
}

export interface FeedbackListItem {
  feedback_id: string
  turn_id: string
  run_id: string | null
  username: string
  user_query: string
  rating: string
  reasons: string[]
  comment: string | null
  created_at: string
  langfuse_url: string | null
}

export interface FeedbackList {
  items: FeedbackListItem[]
  total: number
  offset: number
  limit: number
}
