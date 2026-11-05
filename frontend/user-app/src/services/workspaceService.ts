import type { WorkspaceStatus } from '@shared/index'
import { apiClient } from '@/lib/api-client'

export interface WorkspaceListItem {
  workspace_id: string
  credit_application_id: string
  title: string
  status: WorkspaceStatus
  company_name: string
  tax_code: string
  requested_amount: number | string
  currency: string
  created_at: string
}

export interface SourceDocumentItem {
  doc_id: string
  application_id: string
  workspace_id: string | null
  content_id: string | null
  doc_title: string
  document_type: string | null
  source_url: string
  synced_at: string
}

export interface WorkspaceDetail extends WorkspaceListItem {
  loan_term_months: number
  facility_type: string
  loan_purpose: string | null
  documents: SourceDocumentItem[]
}

export const workspaceService = {
  /**
   * Lấy danh sách workspace mà Credit Analyst được phân công
   */
  listAssigned: async (): Promise<WorkspaceListItem[]> => {
    const { data } = await apiClient.get<WorkspaceListItem[]>('/workspaces')
    return data
  },

  /**
   * Lấy chi tiết một workspace
   */
  getById: async (workspaceId: string): Promise<WorkspaceDetail> => {
    const { data } = await apiClient.get<WorkspaceDetail>(`/workspaces/${workspaceId}`)
    return data
  },
}

