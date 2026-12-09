/**
 * Performance Service — trang "Hiệu năng AI" (Admin Portal).
 *
 * Ánh xạ 1-1 với backend `performance_controller` (module audit, chỉ Admin):
 *   GET /audit/performance/summary | timeseries | errors | models | turns | turns/{id}
 *   GET /audit/feedback-summary | feedback-trend | feedback-list
 */

import { apiClient } from '@/lib/api-client'
import type {
  FeedbackList,
  FeedbackSummary,
  FeedbackTrend,
  PerformanceBucket,
  PerformanceErrors,
  PerformanceFilter,
  PerformanceSortField,
  PerformanceSummary,
  PerformanceTimeseries,
  PerformanceTurnFilter,
  TurnPerformanceDetail,
  TurnPerformanceList,
} from '@shared/index'

/** FastAPI nhận mảng qua alias `models[]`; bỏ qua field rỗng. */
function filterParams(filter: PerformanceFilter): Record<string, string | string[]> {
  const p: Record<string, string | string[]> = {}
  if (filter.since) p['since'] = filter.since
  if (filter.until) p['until'] = filter.until
  if (filter.origin) p['origin'] = filter.origin
  if (filter.models?.length) p['models[]'] = filter.models
  return p
}

export const performanceService = {
  async getSummary(filter: PerformanceFilter): Promise<PerformanceSummary> {
    const { data } = await apiClient.get<PerformanceSummary>('/audit/performance/summary', {
      params: filterParams(filter),
    })
    return data
  },

  async getTimeseries(
    filter: PerformanceFilter,
    bucket?: PerformanceBucket,
  ): Promise<PerformanceTimeseries> {
    const { data } = await apiClient.get<PerformanceTimeseries>('/audit/performance/timeseries', {
      params: { ...filterParams(filter), ...(bucket ? { bucket } : {}) },
    })
    return data
  },

  async getErrors(filter: PerformanceFilter, bucket?: PerformanceBucket): Promise<PerformanceErrors> {
    const { data } = await apiClient.get<PerformanceErrors>('/audit/performance/errors', {
      params: { ...filterParams(filter), ...(bucket ? { bucket } : {}) },
    })
    return data
  },

  async listModels(filter: PerformanceFilter): Promise<string[]> {
    // Danh sách model không được lọc theo chính nó
    const { data } = await apiClient.get<string[]>('/audit/performance/models', {
      params: filterParams({ ...filter, models: undefined }),
    })
    return data
  },

  async listTurns(
    filter: PerformanceFilter,
    opts: { filter: PerformanceTurnFilter; sort: PerformanceSortField; offset: number; limit: number },
  ): Promise<TurnPerformanceList> {
    const { data } = await apiClient.get<TurnPerformanceList>('/audit/performance/turns', {
      params: { ...filterParams(filter), ...opts },
    })
    return data
  },

  async getTurn(turnId: string): Promise<TurnPerformanceDetail> {
    const { data } = await apiClient.get<TurnPerformanceDetail>(`/audit/performance/turns/${turnId}`)
    return data
  },

  /** Phản hồi chuyên viên theo khoảng thời gian (bỏ trống since/until = toàn bộ). */
  async getFeedbackSummary(range: { since?: string; until?: string } = {}): Promise<FeedbackSummary> {
    const { data } = await apiClient.get<FeedbackSummary>('/audit/feedback-summary', { params: range })
    return data
  },

  async getFeedbackTrend(filter: PerformanceFilter, bucket?: PerformanceBucket): Promise<FeedbackTrend> {
    const { data } = await apiClient.get<FeedbackTrend>('/audit/feedback-trend', {
      params: { ...filterParams(filter), ...(bucket ? { bucket } : {}) },
    })
    return data
  },

  async listFeedback(
    filter: PerformanceFilter,
    opts: { rating: 'GOOD' | 'BAD'; offset: number; limit: number },
  ): Promise<FeedbackList> {
    const { data } = await apiClient.get<FeedbackList>('/audit/feedback-list', {
      params: { ...filterParams(filter), ...opts },
    })
    return data
  },
}
