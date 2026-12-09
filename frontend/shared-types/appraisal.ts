import type { FeedbackReason } from './enums'
import type { EnrichedEvidenceOut } from './investigation'

export type AppraisalSectionStatus = 'NOT_GENERATED' | 'GENERATING' | 'FAILED' | 'DONE'

export type AppraisalSectionLabel =
  | 'INSUFFICIENT_EVIDENCE'
  | 'CIC_ID_MISMATCH'
  | 'EXTERNAL_UNAVAILABLE'
  | 'STALE'
  | 'TEMPLATE_CHANGED'
  | 'REMOVED_FROM_TEMPLATE'

export type AppraisalLayout = 'SINGLE' | 'PERIOD' | 'LIST'

export interface AppraisalDisabledInfo {
  by: string
  by_name: string | null
  at: string
  reasons: FeedbackReason[]
  comment: string | null
}

export interface AppraisalSystemSource {
  source_key: string
  group: string
  at: string
}

export interface AppraisalFormulaInfo {
  formula_key: string
  expression: string
  reason: string | null
}

export interface AppraisalCell {
  period: string | null
  row_index: number | null
  display: string | null
  value_text: string | null
  value_number: string | number | null
  flags: string[]
  evidence: EnrichedEvidenceOut | null
  system_source: AppraisalSystemSource | null
  formula: AppraisalFormulaInfo | null
}

export interface AppraisalFieldView {
  field_id: string
  code: string
  name: string
  source_type: 'SYSTEM' | 'EXTRACT' | 'FORMULA' | 'COMMENTARY'
  data_type: string
  deleted: boolean
  disabled: AppraisalDisabledInfo | null
  cells: AppraisalCell[]
}

export interface AppraisalGenerationInfo {
  generation_id: string
  created_at: string
  requested_by: string | null
  hint: string | null
  turn_id: string | null
}

export interface AppraisalCommentary {
  field_id: string | null
  answer: string | null
  evidences: EnrichedEvidenceOut[]
  disabled: AppraisalDisabledInfo | null
}

export interface AppraisalSectionView {
  section_id: string
  title: string
  layout: AppraisalLayout
  deleted: boolean
  status: AppraisalSectionStatus
  labels: AppraisalSectionLabel[]
  generation: AppraisalGenerationInfo | null
  periods: string[]
  row_count: number
  fields: AppraisalFieldView[]
  commentary: AppraisalCommentary | null
  section_evidences: EnrichedEvidenceOut[]
  error: string | null
}

export interface AppraisalPageSummary {
  page_id: string
  title: string
  position: number
  sections_total: number
  sections_by_status: Partial<Record<AppraisalSectionStatus, number>>
  has_labels: boolean
}

/** Tài liệu TipTap (JSON) của trang */
export interface AppraisalDocNode {
  type: string
  attrs?: Record<string, unknown>
  content?: AppraisalDocNode[]
  marks?: Array<{ type: string; attrs?: Record<string, unknown> }>
  text?: string
}

export interface AppraisalDoc {
  type: 'doc'
  content: AppraisalDocNode[]
}

export interface AppraisalPageDetail {
  page_id: string
  title: string
  version_no: number
  doc: AppraisalDoc
  sections: Record<string, AppraisalSectionView>
  read_only: boolean
}

export interface AppraisalSavePageOut {
  version_no: number
  doc: AppraisalDoc
  conflict_block_ids: string[]
  changed_block_ids: string[]
}

export interface AppraisalRefreshOut {
  accepted: string[]
  skipped: string[]
}

export interface AppraisalFieldState {
  field_id: string
  disabled: AppraisalDisabledInfo | null
}

export interface AppraisalHistoryEvent {
  event_id: string
  page_id: string
  block_id: string
  field_id: string | null
  actor_type: 'AI' | 'SYSTEM' | 'USER'
  user_id: string | null
  user_name: string | null
  action: string
  generation_id: string | null
  page_version_id: string | null
  content: AppraisalDocNode | null
  reasons: FeedbackReason[] | null
  comment: string | null
  created_at: string
}
