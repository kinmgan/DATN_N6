export interface WorkspaceExternalContextOut {
  workspace_id: string
  application_id: string
  company_id: string
  company_name: string
  tax_code: string
  cif_code?: string | null
  legal_representative?: string | null
  /** Decimal được serialize thành string/number tùy backend */
  requested_amount?: string | number | null
  facility_type?: string | null
}

export interface CicDirectQueryRequest {
  tax_code?: string | null
}

export interface T24DirectQueryRequest {
  cif_code?: string | null
  /** ISO date YYYY-MM-DD */
  start_date?: string | null
  end_date?: string | null
}

export interface DirectCicQueryOut {
  record_id: string
  workspace_id: string
  system_code: string
  lookup_key: string
  workspace_tax_code: string
  workspace_company_name: string
  queried_at: string
  response_status: string
  identity_mismatch_warning: boolean
  warning_message?: string | null
  report?: Record<string, unknown> | null
}

export interface DirectT24QueryOut {
  record_id: string
  workspace_id: string
  system_code: string
  lookup_key: string
  workspace_cif_code?: string | null
  workspace_company_name: string
  start_date?: string | null
  end_date?: string | null
  queried_at: string
  response_status: string
  identity_mismatch_warning: boolean
  warning_message?: string | null
  summary: Record<string, unknown>
  accounts: Array<Record<string, unknown>>
}

export type ExternalQueryInitiator = 'ANALYST' | 'AI_AGENT'

export interface ExternalQueryRecordDetailOut {
  record_id: string
  workspace_id: string
  system_code: string
  system_name: string
  user_id?: string | null
  run_id?: string | null
  initiated_by: ExternalQueryInitiator
  lookup_key: string
  response_status?: string | null
  response_result?: unknown
  queried_at: string
  start_date?: string | null
  end_date?: string | null
}
