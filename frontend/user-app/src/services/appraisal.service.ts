import type {
  AppraisalConflictResolution,
  AppraisalDoc,
  AppraisalFieldOverrideOut,
  AppraisalFieldState,
  AppraisalFlow,
  AppraisalGeneratePendingOut,
  AppraisalHistoryEvent,
  AppraisalPageDetail,
  AppraisalPageSummary,
  AppraisalRefreshOut,
  AppraisalSavePageOut,
  AppraisalSectionView,
  FeedbackReason,
} from '@shared/index'
import { apiClient } from '@/lib/api-client'

const base = (workspaceId: string) => `/workspaces/${encodeURIComponent(workspaceId)}/appraisal`

export const appraisalService = {
  async listPages(workspaceId: string): Promise<AppraisalPageSummary[]> {
    const { data } = await apiClient.get<AppraisalPageSummary[]>(`${base(workspaceId)}/pages`)
    return data
  },

  async getFlow(workspaceId: string): Promise<AppraisalFlow> {
    const { data } = await apiClient.get<AppraisalFlow>(`${base(workspaceId)}/flow`)
    return data
  },

  async generatePending(workspaceId: string): Promise<AppraisalGeneratePendingOut> {
    const { data } = await apiClient.post<AppraisalGeneratePendingOut>(`${base(workspaceId)}/generate-pending`)
    return data
  },

  async getPage(workspaceId: string, pageId: string): Promise<AppraisalPageDetail> {
    const { data } = await apiClient.get<AppraisalPageDetail>(`${base(workspaceId)}/pages/${pageId}`)
    return data
  },

  async savePage(
    workspaceId: string,
    pageId: string,
    baseVersionNo: number,
    doc: AppraisalDoc,
    resolution?: AppraisalConflictResolution,
  ): Promise<AppraisalSavePageOut> {
    const { data } = await apiClient.put<AppraisalSavePageOut>(
      `${base(workspaceId)}/pages/${pageId}`,
      {
        base_version_no: baseVersionNo,
        doc,
        ...(resolution && { resolutions: resolution.choices, resolved_version_no: resolution.version }),
      },
    )
    return data
  },

  /** `hint`: undefined = giữ chỉ dẫn cũ, '' = bỏ chỉ dẫn */
  async generateSection(workspaceId: string, sectionId: string, hint?: string): Promise<void> {
    await apiClient.post(
      `${base(workspaceId)}/sections/${sectionId}/generate`,
      hint === undefined ? {} : { hint },
    )
  },

  async refreshPage(workspaceId: string, pageId: string): Promise<AppraisalRefreshOut> {
    const { data } = await apiClient.post<AppraisalRefreshOut>(
      `${base(workspaceId)}/pages/${pageId}/refresh`,
    )
    return data
  },

  /** `generationId`: lần sinh đang hiển thị; null khi mục chưa sinh (tắt cho cả hồ sơ) */
  async disableField(
    workspaceId: string,
    fieldId: string,
    generationId: string | null,
    reasons: FeedbackReason[],
    comment: string,
  ): Promise<AppraisalFieldState> {
    const { data } = await apiClient.post<AppraisalFieldState>(
      `${base(workspaceId)}/fields/${fieldId}/disable`,
      { generation_id: generationId, reasons, comment },
    )
    return data
  },

  async enableField(workspaceId: string, fieldId: string): Promise<AppraisalFieldState> {
    const { data } = await apiClient.post<AppraisalFieldState>(
      `${base(workspaceId)}/fields/${fieldId}/enable`,
      {},
    )
    return data
  },

  /** `valueText`: mức đánh giá mới; `null` để hoàn tác về kết quả AI */
  async overrideField(
    workspaceId: string,
    fieldId: string,
    generationId: string | null,
    valueText: string | null,
    comment?: string | null,
  ): Promise<AppraisalFieldOverrideOut> {
    const { data } = await apiClient.post<AppraisalFieldOverrideOut>(
      `${base(workspaceId)}/fields/${fieldId}/override`,
      { generation_id: generationId, value_text: valueText, comment: comment ?? null },
    )
    return data
  },

  async listHistory(
    workspaceId: string,
    params: { page_id?: string; block_id?: string; user_id?: string; before?: string; limit?: number },
  ): Promise<AppraisalHistoryEvent[]> {
    const { data } = await apiClient.get<AppraisalHistoryEvent[]>(`${base(workspaceId)}/history`, {
      params,
    })
    return data
  },

  async getGeneration(workspaceId: string, generationId: string): Promise<AppraisalSectionView> {
    const { data } = await apiClient.get<AppraisalSectionView>(
      `${base(workspaceId)}/generations/${generationId}`,
    )
    return data
  },
}
