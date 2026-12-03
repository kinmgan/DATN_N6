import type { GenerateOverviewOut, OverviewOut } from '@shared/index'
import { apiClient } from '@/lib/api-client'

export const overviewService = {
  async getOverview(workspaceId: string): Promise<OverviewOut> {
    const { data } = await apiClient.get<OverviewOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/overview`,
    )
    return data
  },

  /** Bỏ trống `sectionIds` = cập nhật tất cả các khối. */
  async generateOverview(
    workspaceId: string,
    sectionIds?: string[],
  ): Promise<GenerateOverviewOut> {
    const { data } = await apiClient.post<GenerateOverviewOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/overview/generate`,
      sectionIds && sectionIds.length > 0 ? { section_ids: sectionIds } : {},
    )
    return data
  },
}
