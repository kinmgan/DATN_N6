import type { AppraisalLayout, AppraisalSourceType } from '@/services/appraisalTemplatesService'

export const LAYOUT_LABEL: Record<AppraisalLayout, string> = {
  SINGLE: 'Giá trị đơn (SINGLE)',
  PERIOD: 'Theo kỳ (PERIOD)',
  LIST: 'Danh sách dòng (LIST)',
}

export const SOURCE_TYPE_LABEL: Record<AppraisalSourceType, string> = {
  SYSTEM: 'Hệ thống (LOS/CIC/T24)',
  EXTRACT: 'AI bóc tách từ tài liệu',
  FORMULA: 'Công thức',
  COMMENTARY: 'Nhận xét',
}

export const SHOW_CONDITION_LABEL: Record<string, string> = {
  HAS_COLLATERAL: 'Chỉ hiện khi có tài sản bảo đảm',
}
