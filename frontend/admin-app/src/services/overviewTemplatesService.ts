/**
 * Service layer quản lý template Tổng quan hồ sơ (Admin)
 * Ánh xạ 1-1 với backend: app/modules/overview/controllers/overview_admin_controller.py
 */

import axios from 'axios'
import type {
  OverviewSectionCreateIn,
  OverviewSectionUpdateIn,
  OverviewTemplate,
  OverviewTemplateCreateIn,
  OverviewTemplateDetail,
  OverviewTemplateSection,
  OverviewTemplateUpdateIn,
} from '@shared/index'
import { apiClient } from '@/lib/api-client'

export const overviewTemplatesService = {
  list: async (): Promise<OverviewTemplate[]> => {
    const { data } = await apiClient.get<OverviewTemplate[]>('/admin/overview-templates')
    return data
  },

  get: async (templateId: string): Promise<OverviewTemplateDetail> => {
    const { data } = await apiClient.get<OverviewTemplateDetail>(
      `/admin/overview-templates/${templateId}`,
    )
    return data
  },

  create: async (body: OverviewTemplateCreateIn): Promise<OverviewTemplate> => {
    const { data } = await apiClient.post<OverviewTemplate>('/admin/overview-templates', body)
    return data
  },

  update: async (templateId: string, body: OverviewTemplateUpdateIn): Promise<OverviewTemplate> => {
    const { data } = await apiClient.patch<OverviewTemplate>(
      `/admin/overview-templates/${templateId}`,
      body,
    )
    return data
  },

  remove: async (templateId: string): Promise<void> => {
    await apiClient.delete(`/admin/overview-templates/${templateId}`)
  },

  activate: async (templateId: string): Promise<OverviewTemplate> => {
    const { data } = await apiClient.post<OverviewTemplate>(
      `/admin/overview-templates/${templateId}/activate`,
    )
    return data
  },

  addSection: async (
    templateId: string,
    body: OverviewSectionCreateIn,
  ): Promise<OverviewTemplateSection> => {
    const { data } = await apiClient.post<OverviewTemplateSection>(
      `/admin/overview-templates/${templateId}/sections`,
      body,
    )
    return data
  },

  updateSection: async (
    sectionId: string,
    body: OverviewSectionUpdateIn,
  ): Promise<OverviewTemplateSection> => {
    const { data } = await apiClient.patch<OverviewTemplateSection>(
      `/admin/overview-sections/${sectionId}`,
      body,
    )
    return data
  },

  removeSection: async (sectionId: string): Promise<void> => {
    await apiClient.delete(`/admin/overview-sections/${sectionId}`)
  },

  reorderSections: async (
    templateId: string,
    sectionIds: string[],
  ): Promise<OverviewTemplateSection[]> => {
    const { data } = await apiClient.put<OverviewTemplateSection[]>(
      `/admin/overview-templates/${templateId}/sections/order`,
      { section_ids: sectionIds },
    )
    return data
  },
}

/** Đổi thuật ngữ kỹ thuật trong thông báo backend sang từ ngữ trên giao diện admin */
function friendlyWording(message: string): string {
  return message
    .replace(/\(is_active\s*=\s*false\)/g, '')
    .replace(/section_id/g, 'khối')
    .replace(/section/gi, 'khối')
    .replace(/overview/gi, 'tổng quan')
    .replace(/template/gi, 'mẫu')
    .replace(/\s{2,}/g, ' ')
    .replace(/^./, (c) => c.toUpperCase())
}

/** Chuyển lỗi API thành thông báo tiếng Việt thân thiện (400/409/422 ưu tiên thông điệp của backend) */
export function describeOverviewError(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status
    const message: unknown = error.response?.data?.error?.message
    const backendMessage =
      typeof message === 'string' && message.trim() ? friendlyWording(message) : null
    if (status === 409) {
      return backendMessage ?? 'Thao tác bị từ chối vì dữ liệu đang được sử dụng.'
    }
    if (status === 400) {
      return backendMessage ?? 'Yêu cầu không hợp lệ, vui lòng kiểm tra lại.'
    }
    if (status === 422) {
      return 'Dữ liệu nhập chưa hợp lệ. Vui lòng kiểm tra tiêu đề, nội dung câu hỏi và độ dài tối đa.'
    }
    if (status === 404) return 'Không tìm thấy dữ liệu, có thể đã bị xóa. Vui lòng tải lại trang.'
    if (status === 403) return 'Bạn không có quyền thực hiện thao tác này.'
    if (!error.response) return 'Không kết nối được máy chủ. Vui lòng thử lại.'
  }
  return fallback
}
