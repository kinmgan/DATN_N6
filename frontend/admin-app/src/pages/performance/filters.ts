import type { PerformanceFilter, PerformanceOrigin, PerformanceTurnFilter } from '@shared/index'

export type RangeKey = '24h' | '7d' | '30d'

/** Bộ lọc nhanh trên tab Lượt chạy (gộp thêm danh sách phản hồi chưa tốt). */
export type TurnQuickFilter = PerformanceTurnFilter | 'bad_feedback'

export const TURN_QUICK_FILTERS: { value: TurnQuickFilter; label: string }[] = [
  { value: 'slowest', label: 'Chậm nhất' },
  { value: 'errors', label: 'Lỗi' },
  { value: 'bad_feedback', label: 'Đánh giá chưa tốt' },
  { value: 'all', label: 'Tất cả' },
]

export const RANGE_OPTIONS: { value: RangeKey; label: string; hours: number }[] = [
  { value: '24h', label: '24 giờ', hours: 24 },
  { value: '7d', label: '7 ngày', hours: 24 * 7 },
  { value: '30d', label: '30 ngày', hours: 24 * 30 },
]

export const ORIGIN_OPTIONS: { value: PerformanceOrigin; label: string }[] = [
  { value: 'CHAT', label: 'Chat' },
  { value: 'APPRAISAL', label: 'Trang thẩm định' },
  { value: 'ALL', label: 'Tất cả' },
]

/** Bộ lọc chung của 4 tab (lưu trên URL). */
export interface PerformanceParams {
  range: RangeKey
  models: string[]
  origin: PerformanceOrigin
}

export const DEFAULT_PARAMS: PerformanceParams = { range: '7d', models: [], origin: 'CHAT' }

/** Khoảng thời gian tính tại lúc gọi API (không tính lúc render) để "Làm mới" luôn lấy đến hiện tại. */
export function buildFilter(params: PerformanceParams): PerformanceFilter {
  const hours = RANGE_OPTIONS.find((r) => r.value === params.range)?.hours ?? 24 * 7
  const until = new Date()
  const since = new Date(until.getTime() - hours * 3600 * 1000)
  return {
    since: since.toISOString(),
    until: until.toISOString(),
    models: params.models,
    origin: params.origin,
  }
}

export function paramsKey(params: PerformanceParams, refreshToken: number): string {
  return `${params.range}|${params.origin}|${params.models.join(',')}|${refreshToken}`
}

export interface TabProps {
  params: PerformanceParams
  /** Tăng lên mỗi lần bấm "Làm mới" để các tab tải lại. */
  refreshToken: number
}
