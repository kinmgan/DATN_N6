/**
 * Service layer cho Credit Applications API
 * Ánh xạ 1-1 với backend CreditApplicationController
 */

import type {
  ApplicationStatus,
  DocumentProcessingStatus,
  WorkspaceStatus,
} from '@shared/index'
import { ADMIN_ACCESS_TOKEN_KEY, apiClient } from '@/lib/api-client'

export interface WorkspaceRealtimeEvent {
  type: 'workspace_ready' | 'workspace_progress' | 'workspace_failed' | 'connected'
  workspace_id?: string
  application_id?: string | null
  workspace_status?: WorkspaceStatus
  title?: string
  step?: string
  error_message?: string | null
  has_failures?: boolean
  total_documents?: number
  indexed_documents?: number
  failed_documents?: number
  pending_documents?: number
}

export interface ApplicationDocumentItem {
  doc_id: string
  content_id: string | null
  doc_title: string
  document_type: string | null
  source_url: string
  status: DocumentProcessingStatus
  page_count: number | null
  error_message: string | null
  synced_at: string
}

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
  total_documents?: number
  indexed_documents?: number
  failed_documents?: number
  pending_documents?: number
  processing_step?: string | null
  processing_error?: string | null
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
  documents?: ApplicationDocumentItem[]
}

export interface RetryApplicationResult {
  application_id: string
  workspace_id: string
  workspace_status: WorkspaceStatus
  message: string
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

export interface AssignmentResult {
  application_id: string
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

  retryProcessing: async (
    applicationId: string,
    docId?: string
  ): Promise<RetryApplicationResult> => {
    const { data } = await apiClient.post<RetryApplicationResult>(
      `/credit/applications/${applicationId}/retry`,
      docId ? { doc_id: docId } : {}
    )
    return data
  },

  close: async (applicationId: string, reason?: string): Promise<CreditApplicationDetail> => {
    const { data } = await apiClient.post<CreditApplicationDetail>(
      `/credit/applications/${applicationId}/close`,
      reason ? { reason } : {}
    )
    return data
  },

  assignAnalyst: async (
    applicationId: string,
    analystId: string | null
  ): Promise<AssignmentResult> => {
    const { data } = await apiClient.put<AssignmentResult>(
      `/credit/applications/${applicationId}/assignment`,
      { analyst_id: analystId }
    )
    return data
  },

  revokeAnalyst: async (applicationId: string): Promise<AssignmentResult> => {
    const { data } = await apiClient.delete<AssignmentResult>(
      `/credit/applications/${applicationId}/assignment`
    )
    return data
  },

  syncLos: async (): Promise<{ synced: number; message: string }> => {
    const { data } = await apiClient.post<{ synced: number; message: string }>('/credit/applications/sync-los')
    return data
  },

  subscribeApplicationEvents: (
    onEvent: (event: WorkspaceRealtimeEvent) => void
  ): (() => void) => {
    const controller = new AbortController()
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null

    const connect = async () => {
      if (controller.signal.aborted) return
      const token = localStorage.getItem(ADMIN_ACCESS_TOKEN_KEY)
      if (!token) return

      try {
        const response = await fetch('/api/v1/credit/applications/events', {
          method: 'GET',
          headers: {
            Accept: 'text/event-stream',
            Authorization: `Bearer ${token}`,
          },
          signal: controller.signal,
        })

        if (!response.ok || !response.body) {
          throw new Error(`SSE status ${response.status}`)
        }

        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''

        while (!controller.signal.aborted) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          const parts = buffer.split('\n\n')
          buffer = parts.pop() ?? ''

          for (const block of parts) {
            for (const line of block.split('\n')) {
              if (line.startsWith('data: ')) {
                try {
                  const parsed = JSON.parse(line.slice(6).trim()) as WorkspaceRealtimeEvent
                  onEvent(parsed)
                } catch {
                  // Ignore malformed SSE payload
                }
              }
            }
          }
        }
      } catch {
        // Reconnect if not intentionally aborted
      }

      if (!controller.signal.aborted) {
        reconnectTimer = setTimeout(connect, 3000)
      }
    }

    void connect()

    return () => {
      controller.abort()
      if (reconnectTimer) clearTimeout(reconnectTimer)
    }
  },
}
