import type {
  ThreadCreate,
  ThreadDetailOut,
  TurnCreate,
  TurnOut,
} from '@shared/index'
import { apiClient } from '@/lib/api-client'

export const conversationService = {
  async createThread(
    workspaceId: string,
    payload: ThreadCreate,
  ): Promise<ThreadDetailOut> {
    const { data } = await apiClient.post<ThreadDetailOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads`,
      payload,
    )
    return data
  },

  async getThread(
    workspaceId: string,
    threadId: string,
  ): Promise<ThreadDetailOut> {
    const { data } = await apiClient.get<ThreadDetailOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}`,
    )
    return data
  },

  async createTurn(
    workspaceId: string,
    threadId: string,
    payload: TurnCreate,
  ): Promise<TurnOut> {
    const { data } = await apiClient.post<TurnOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns`,
      payload,
    )
    return data
  },
}

