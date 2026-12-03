import type { RunStatus, TerminationReason, TurnStatus } from './enums'
import type { EnrichedEvidenceOut } from './investigation'

export type SectionWidth = 'FULL' | 'HALF'
export type SectionStyle = 'DEFAULT' | 'HIGHLIGHT' | 'WARNING'

/** Kết quả mới nhất của một khối tổng quan (phía chuyên viên) */
export interface OverviewResultOut {
  turn_id: string
  thread_id: string
  status: TurnStatus
  is_stuck: boolean
  answer: string | null
  run_status: RunStatus | null
  termination_reason: TerminationReason | null
  evidences: EnrichedEvidenceOut[]
  generated_at: string
  is_stale: boolean
}

export interface OverviewSectionOut {
  section_id: string
  title: string
  width: SectionWidth
  style: SectionStyle
  icon: string | null
  position: number
  result: OverviewResultOut | null
}

export interface OverviewOut {
  template_id: string | null
  template_name: string | null
  sections: OverviewSectionOut[]
  has_active_template: boolean
  needs_generation: boolean
  is_generating: boolean
}

export interface GenerateOverviewIn {
  /** Bỏ trống = cập nhật tất cả các khối */
  section_ids?: string[] | null
}

export interface GenerateOverviewOut {
  accepted_section_ids: string[]
  skipped_section_ids: string[]
}

// ─── Phía quản trị viên: quản lý template ──────────────────────────────────────

/** Tập key icon cố định, khớp với iconMap của user-app (components/overview/iconMap.ts) */
export const OVERVIEW_ICON_KEYS = [
  'user',
  'users',
  'wallet',
  'banknote',
  'trending-up',
  'home',
  'building',
  'history',
  'alert',
  'shield',
  'file-text',
  'briefcase',
  'calendar',
  'info',
] as const

export type OverviewIconKey = (typeof OVERVIEW_ICON_KEYS)[number]

export interface OverviewTemplate {
  template_id: string
  name: string
  description: string | null
  is_active: boolean
  section_count: number
  created_at: string
  updated_at: string
}

export interface OverviewTemplateSection {
  section_id: string
  template_id: string
  position: number
  title: string
  prompt: string
  width: SectionWidth
  style: SectionStyle
  icon: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface OverviewTemplateDetail extends OverviewTemplate {
  sections: OverviewTemplateSection[]
}

export interface OverviewTemplateCreateIn {
  name: string
  description?: string | null
}

export interface OverviewTemplateUpdateIn {
  name?: string
  description?: string | null
}

export interface OverviewSectionCreateIn {
  title: string
  prompt: string
  width: SectionWidth
  style: SectionStyle
  icon?: string | null
}

export interface OverviewSectionUpdateIn {
  title?: string
  prompt?: string
  width?: SectionWidth
  style?: SectionStyle
  icon?: string | null
  is_active?: boolean
}
