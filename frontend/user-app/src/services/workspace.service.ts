import type { ThreadOut, WorkspaceBookmarkOut, WorkspaceOut } from '@shared/index'
import { apiClient } from '@/lib/api-client'

export interface PaginationParams {
  offset?: number
  limit?: number
}

export const workspaceService = {
  async listWorkspaces(): Promise<WorkspaceOut[]> {
    const { data } = await apiClient.get<WorkspaceOut[]>('/workspaces')
    return data
  },

  async getWorkspace(workspaceId: string): Promise<WorkspaceOut> {
    const { data } = await apiClient.get<WorkspaceOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}`,
    )
    return data
  },

  async listThreads(workspaceId: string, params?: PaginationParams): Promise<ThreadOut[]> {
    const { data } = await apiClient.get<ThreadOut[]>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads`,
      { params },
    )
    return data
  },

  async listBookmarks(
    workspaceId: string,
    params?: PaginationParams,
  ): Promise<WorkspaceBookmarkOut[]> {
    const { data } = await apiClient.get<WorkspaceBookmarkOut[]>(
      `/workspaces/${encodeURIComponent(workspaceId)}/bookmarks`,
      { params },
    )
    return data
  },
}

