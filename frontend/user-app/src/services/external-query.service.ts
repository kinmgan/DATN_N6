import type {
  CicDirectQueryRequest,
  DirectCicQueryOut,
  DirectT24QueryOut,
  ExternalQueryRecordDetailOut,
  T24DirectQueryRequest,
  WorkspaceExternalContextOut,
  WorkspaceLatestExternalQueriesOut,
} from '@shared/index'
import { apiClient } from '@/lib/api-client'

const base = (workspaceId: string) =>
  `/workspaces/${encodeURIComponent(workspaceId)}/external-queries`

export const externalQueryService = {
  async getContext(workspaceId: string): Promise<WorkspaceExternalContextOut> {
    const { data } = await apiClient.get<WorkspaceExternalContextOut>(`${base(workspaceId)}/context`)
    return data
  },

  async getLatest(workspaceId: string): Promise<WorkspaceLatestExternalQueriesOut> {
    const { data } = await apiClient.get<WorkspaceLatestExternalQueriesOut>(`${base(workspaceId)}/latest`)
    return data
  },

  async queryCic(workspaceId: string, payload: CicDirectQueryRequest): Promise<DirectCicQueryOut> {
    const { data } = await apiClient.post<DirectCicQueryOut>(`${base(workspaceId)}/cic`, payload)
    return data
  },

  async queryT24(workspaceId: string, payload: T24DirectQueryRequest): Promise<DirectT24QueryOut> {
    const { data } = await apiClient.post<DirectT24QueryOut>(`${base(workspaceId)}/t24`, payload)
    return data
  },

  async getRecordDetail(
    workspaceId: string,
    recordId: string,
  ): Promise<ExternalQueryRecordDetailOut> {
    const { data } = await apiClient.get<ExternalQueryRecordDetailOut>(
      `${base(workspaceId)}/${encodeURIComponent(recordId)}`,
    )
    return data
  },
}
