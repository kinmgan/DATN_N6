/**
 * Service layer cho Credit Applications API
 * Ánh xạ 1-1 với backend CreditApplicationController
 */

import type { ApplicationStatus, WorkspaceStatus } from '@shared/index'
import { apiClient } from '@/lib/api-client'

export interface CreditApplicationListItem {
  application_id: string
  display_id: string
  company_id: string
  company_name: string
  tax_code: string
  requested_amount: number | string
  currency: string
  loan_term_months: number
  facility_type: string
  loan_purpose: string | null
  has_collateral: boolean
  status: ApplicationStatus
  onboard_at: string
  workspace_id: string | null
  workspace_status: WorkspaceStatus | null
  assigned_analyst_id: string | null
  assigned_analyst_name: string | null
}

export interface CreditApplicationDetail extends CreditApplicationListItem {
  company: {
    company_id: string
    company_name: string
    charter_capital: number | string | null
    company_type: string | null
    legal_representative: string | null
    tax_code: string
    cif_code: string | null
    business_address: string | null
    industry: string | null
    established_date: string | null
  }
  source_document_count: number
}

export interface ProcessResult {
  application_id: string
  application_status: ApplicationStatus
  workspace_id: string
  workspace_status: WorkspaceStatus
  assigned_analyst_id: string | null
  assigned_analyst_name: string | null
  message: string
}

export interface CreditApplicationListResponse {
  items: CreditApplicationListItem[]
  total: number
  offset: number
  limit: number
}

export interface ListApplicationsParams {
  search?: string
  status?: ApplicationStatus | ''
  offset?: number
  limit?: number
}

export const applicationsService = {
  // Step 2: getAllCreditApplication()
  getAllCreditApplication: async (
    params: ListApplicationsParams = {}
  ): Promise<CreditApplicationListResponse> => {
    const p: Record<string, string | number> = {}
    if (params.search) p.search = params.search
    if (params.status) p.status = params.status
    if (params.offset !== undefined) p.offset = params.offset
    if (params.limit !== undefined) p.limit = params.limit

    const { data } = await apiClient.get<CreditApplicationListResponse>('/credit/applications', { params: p })
    return data
  },

  // Giữ alias tương thích
  list: async (params: ListApplicationsParams = {}): Promise<CreditApplicationListResponse> => {
    return applicationsService.getAllCreditApplication(params)
  },

  // Step 10: getApplicationDetails(applicationId)
  getApplicationDetails: async (applicationId: string): Promise<CreditApplicationDetail> => {
    const { data } = await apiClient.get<CreditApplicationDetail>(`/credit/applications/${applicationId}`)
    return data
  },

  // Giữ alias tương thích
  get: async (applicationId: string): Promise<CreditApplicationDetail> => {
    return applicationsService.getApplicationDetails(applicationId)
  },

  // Step 18: processApplication(application_id)
  processApplication: async (applicationId: string, analystId?: string): Promise<ProcessResult> => {
    const { data } = await apiClient.post<ProcessResult>(
      `/credit/applications/${applicationId}/process`,
      analystId ? { analyst_id: analystId } : {}
    )
    return data
  },

  // Giữ alias tương thích
  process: async (applicationId: string, analystId?: string): Promise<ProcessResult> => {
    return applicationsService.processApplication(applicationId, analystId)
  },

  close: async (applicationId: string, reason?: string): Promise<CreditApplicationDetail> => {
    const { data } = await apiClient.post<CreditApplicationDetail>(
      `/credit/applications/${applicationId}/close`,
      reason ? { reason } : {}
    )
    return data
  },

  syncLos: async (): Promise<{ synced: number; message: string }> => {
    const { data } = await apiClient.post<{ synced: number; message: string }>('/credit/applications/sync-los')
    return data
  },
}
