/**
 * Service layer cho quản lý template thẩm định (Admin)
 * Ánh xạ 1-1 với backend: app/modules/appraisal/controllers/appraisal_admin_controller.py
 */

import { apiClient } from '@/lib/api-client'

export type AppraisalLayout = 'SINGLE' | 'PERIOD' | 'LIST'
export type AppraisalSourceType = 'SYSTEM' | 'EXTRACT' | 'FORMULA' | 'COMMENTARY'
export type AppraisalDataType = 'MONEY' | 'PERCENT' | 'NUMBER' | 'TEXT' | 'DATE' | 'BOOLEAN' | 'CHOICE'

export interface SourceKeyOut {
  key: string
  group: string
  label: string
  layout: AppraisalLayout
  data_type: AppraisalDataType
  list_root: string | null
}

export interface FormulaKeyOut {
  key: string
  label: string
  expression: string
  source_field_codes: string[]
  data_type: AppraisalDataType
  requires_previous_period: boolean
}

export interface DataTypeOut {
  key: AppraisalDataType
  label: string
}

export interface AppraisalCatalog {
  source_keys: SourceKeyOut[]
  formula_keys: FormulaKeyOut[]
  data_types: DataTypeOut[]
}

export interface TemplateOut {
  template_id: string
  name: string
  description: string | null
  is_active: boolean
  page_count: number
  section_count: number
  created_by: string | null
  created_at: string
  updated_at: string
}

export interface FieldOut {
  field_id: string
  section_id: string
  code: string
  name: string
  source_type: AppraisalSourceType
  data_type: AppraisalDataType
  options: string[] | null
  hint: string | null
  source_key: string | null
  formula_key: string | null
  position: number
}

export interface SectionOut {
  section_id: string
  page_id: string
  title: string
  layout: AppraisalLayout
  instruction: string | null
  position: number
  fields: FieldOut[]
}

export interface PageOut {
  page_id: string
  template_id: string
  title: string
  position: number
  show_condition: 'HAS_COLLATERAL' | null
  sections: SectionOut[]
}

export interface TemplateDetailOut extends TemplateOut {
  pages: PageOut[]
}

export interface FieldInput {
  code: string
  name: string
  source_type: AppraisalSourceType
  data_type: AppraisalDataType
  options?: string[] | null
  hint?: string | null
  source_key?: string | null
  formula_key?: string | null
}

const T = '/admin/appraisal-templates'

export const appraisalTemplatesService = {
  async catalog(): Promise<AppraisalCatalog> {
    return (await apiClient.get<AppraisalCatalog>('/admin/appraisal-catalog')).data
  },
  async list(): Promise<TemplateOut[]> {
    return (await apiClient.get<TemplateOut[]>(T)).data
  },
  async get(templateId: string): Promise<TemplateDetailOut> {
    return (await apiClient.get<TemplateDetailOut>(`${T}/${templateId}`)).data
  },
  async create(body: { name: string; description?: string | null; clone_from?: string | null }) {
    return (await apiClient.post<TemplateDetailOut>(T, body)).data
  },
  async update(templateId: string, body: { name?: string; description?: string | null }) {
    return (await apiClient.patch<TemplateOut>(`${T}/${templateId}`, body)).data
  },
  async remove(templateId: string): Promise<void> {
    await apiClient.delete(`${T}/${templateId}`)
  },
  async activate(templateId: string): Promise<TemplateOut> {
    return (await apiClient.post<TemplateOut>(`${T}/${templateId}/activate`)).data
  },

  async createPage(templateId: string, body: { title: string; show_condition?: 'HAS_COLLATERAL' | null }) {
    return (await apiClient.post(`${T}/${templateId}/pages`, body)).data
  },
  async updatePage(pageId: string, body: { title?: string; show_condition?: 'HAS_COLLATERAL' | null }) {
    return (await apiClient.patch(`/admin/appraisal-pages/${pageId}`, body)).data
  },
  async deletePage(pageId: string): Promise<void> {
    await apiClient.delete(`/admin/appraisal-pages/${pageId}`)
  },
  async reorderPages(templateId: string, pageIds: string[]) {
    await apiClient.put(`${T}/${templateId}/pages/order`, { page_ids: pageIds })
  },

  async createSection(pageId: string, body: { title: string; layout: AppraisalLayout; instruction?: string | null }) {
    return (await apiClient.post(`/admin/appraisal-pages/${pageId}/sections`, body)).data
  },
  async updateSection(
    sectionId: string,
    body: { title?: string; layout?: AppraisalLayout; instruction?: string | null },
  ) {
    return (await apiClient.patch(`/admin/appraisal-sections/${sectionId}`, body)).data
  },
  async deleteSection(sectionId: string): Promise<void> {
    await apiClient.delete(`/admin/appraisal-sections/${sectionId}`)
  },
  async reorderSections(pageId: string, sectionIds: string[]) {
    await apiClient.put(`/admin/appraisal-pages/${pageId}/sections/order`, { section_ids: sectionIds })
  },

  async createField(sectionId: string, body: FieldInput) {
    return (await apiClient.post(`/admin/appraisal-sections/${sectionId}/fields`, body)).data
  },
  async updateField(fieldId: string, body: Partial<FieldInput>) {
    return (await apiClient.patch(`/admin/appraisal-fields/${fieldId}`, body)).data
  },
  async deleteField(fieldId: string): Promise<void> {
    await apiClient.delete(`/admin/appraisal-fields/${fieldId}`)
  },
  async reorderFields(sectionId: string, fieldIds: string[]) {
    await apiClient.put(`/admin/appraisal-sections/${sectionId}/fields/order`, { field_ids: fieldIds })
  },
}

export { getErrorMessage } from '@/lib/api-client'
