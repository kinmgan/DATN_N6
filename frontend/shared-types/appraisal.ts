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
  | 'CROSS_CHECK_ALERT'

export type AppraisalLayout = 'SINGLE' | 'PERIOD' | 'LIST'

export interface AppraisalDisabledInfo {
  by: string
  by_name: string | null
  at: string
  reasons: FeedbackReason[]
  comment: string | null
}

export interface AppraisalFieldOverrideInfo {
  value_text: string
  by: string
  by_name: string | null
  at: string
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
  detail?: string | null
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
  options?: string[] | null
  deleted: boolean
  disabled: AppraisalDisabledInfo | null
  /** Đang hiệu lực nhưng từng bị vô hiệu hóa ở một lần sinh trước */
  previously_disabled: AppraisalDisabledInfo | null
  override?: AppraisalFieldOverrideInfo | null
  previously_overridden?: AppraisalFieldOverrideInfo | null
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
  previously_disabled: AppraisalDisabledInfo | null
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

export type AppraisalConflictChoice = 'MINE' | 'THEIRS'

/** Đoạn mà người đang lưu và người khác thay đổi khác nhau */
export interface AppraisalConflict {
  block_id: string
  mine: AppraisalDocNode
  /** null: bên kia đã xóa đoạn này */
  theirs: AppraisalDocNode | null
  theirs_user_id: string | null
  theirs_user_name: string | null
  theirs_at: string | null
}

export interface AppraisalConflictResolution {
  /** Phiên bản trên server mà người dùng đã xem khi chọn */
  version: number
  choices: Record<string, AppraisalConflictChoice>
}

export interface AppraisalSavePageOut {
  /** false: có xung đột, chưa ghi gì; `version_no`/`doc` là bản mới nhất trên server */
  saved: boolean
  version_no: number
  doc: AppraisalDoc
  conflicts: AppraisalConflict[]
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

export interface AppraisalFieldOverrideOut {
  field_id: string
  override: AppraisalFieldOverrideInfo | null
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

// ── Luồng thẩm định: 4 giai đoạn có khóa ─────────────────────────────────────

export type AppraisalVerdict = 'PASS' | 'NEEDS_SUPPLEMENT' | 'FAIL'

/** PENDING: còn mục chưa sinh xong (xám) */
export type AppraisalStageStatus = 'PENDING' | AppraisalVerdict

export interface AppraisalVerdictItem {
  section_id: string
  page_id: string
  title: string
  status: AppraisalSectionStatus
  /** null: mục chưa sinh xong */
  result: AppraisalVerdict | null
  /** Chuyên viên đã vô hiệu hóa mọi ô kết luận của mục */
  overridden: boolean
}

export interface AppraisalStage {
  stage: number
  label: string
  status: AppraisalStageStatus
  /** Giai đoạn trước chưa đạt */
  locked: boolean
  page_ids: string[]
  total: number
  done: number
  generating: number
  failed: number
  /** Mục có ô kết luận của giai đoạn */
  items: AppraisalVerdictItem[]
}

export interface AppraisalFlowBrief {
  company_name: string | null
  requested_amount: string | null
  loan_term_months: string | null
  loan_purpose: string | null
  clarification_count: number
  clarification_section_id: string | null
  clarification_page_id: string | null
  assessment_section_id: string | null
  assessment_page_id: string | null
  has_conclusion: boolean
  conclusion_decision?: 'APPROVE' | 'CONDITIONAL' | 'REJECT' | null
}

export interface AppraisalFlow {
  stages: AppraisalStage[]
  brief?: AppraisalFlowBrief | null
}

export interface AppraisalGeneratePendingOut {
  accepted: string[]
}
