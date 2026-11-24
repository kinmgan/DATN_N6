/**
 * Service layer cho Knowledge Base CRUD API
 * Ánh xạ 1-1 với backend: app/modules/knowledge/controllers/knowledge_controller.py
 */

import type { DocumentProcessingStatus } from '@shared/index'
import { apiClient } from '@/lib/api-client'

// ─── Types (mirror backend DTOs) ─────────────────────────────────────────────

export interface KnowledgeCategoryOut {
  knowledge_category_id: string
  title: string
  created_at: string
  document_count?: number
}

export interface KnowledgeCategoryListResponse {
  items: KnowledgeCategoryOut[]
  total: number
  offset: number
  limit: number
}

export interface DocumentContentOut {
  content_id: string
  content_hash: string
  mime_type: string
  file_size_bytes: number
  page_count: number | null
  created_at: string
  status: DocumentProcessingStatus
}

export interface KnowledgeVersionDetailOut {
  version_id: string
  knowledge_document_id: string
  content_id: string
  version_number: number
  title: string
  effective_date: string | null
  expiry_date: string | null
  updated_at: string
  content: DocumentContentOut
}

export interface KnowledgeDocumentListItemOut {
  doc_id: string
  knowledge_category_id: string
  category_title: string
  latest_version: KnowledgeVersionDetailOut | null
  version_count: number
}

export interface KnowledgeDocumentDetailOut {
  doc_id: string
  knowledge_category_id: string
  category_title: string
  versions: KnowledgeVersionDetailOut[]
}

export interface KnowledgeDocumentListResponse {
  items: KnowledgeDocumentListItemOut[]
  total: number
  offset: number
  limit: number
}

export interface ListDocumentsParams {
  category_id?: string
  status?: DocumentProcessingStatus | ''
  search?: string
  active_only?: boolean
  offset?: number
  limit?: number
}

export interface UploadDocumentInput {
  knowledge_category_id: string
  title: string
  file: File
  effective_date?: string
  expiry_date?: string
}

export interface UploadVersionInput {
  title: string
  file: File
  effective_date?: string
  expiry_date?: string
}

export interface UpdateVersionInput {
  title?: string
  effective_date?: string | null
  expiry_date?: string | null
}

export interface SearchKnowledgeParams {
  q: string
  category_id?: string
  active_only?: boolean
  top_k?: number
}

export interface KnowledgeSearchHitOut {
  chunk_id: string
  content_id: string
  doc_id: string | null
  version_id: string | null
  document_title: string | null
  chunk_text: string
  page_number: number | null
  distance: number
}

export interface KnowledgeSearchResponse {
  query: string
  items: KnowledgeSearchHitOut[]
}

/** Trạng thái còn đang xử lý ở worker (cần làm mới để thấy kết quả cuối). */
export const PROCESSING_STATUSES: readonly DocumentProcessingStatus[] = ['PENDING', 'TEXT_EXTRACTED']

export function getApiErrorMessage(err: unknown, fallback = 'Có lỗi xảy ra, vui lòng thử lại.'): string {
  return (
    (err as { response?: { data?: { error?: { message?: string } } } })?.response?.data?.error
      ?.message ?? fallback
  )
}

// ─── API calls ────────────────────────────────────────────────────────────────

export const knowledgeService = {
  // Categories
  listCategories: async (search?: string, offset = 0, limit = 100): Promise<KnowledgeCategoryListResponse> => {
    const params: Record<string, string | number> = { offset, limit }
    if (search) params.search = search
    const { data } = await apiClient.get<KnowledgeCategoryListResponse>('/knowledge/categories', { params })
    return data
  },

  createCategory: async (title: string): Promise<KnowledgeCategoryOut> => {
    const { data } = await apiClient.post<KnowledgeCategoryOut>('/knowledge/categories', { title })
    return data
  },

  updateCategory: async (categoryId: string, title: string): Promise<KnowledgeCategoryOut> => {
    const { data } = await apiClient.patch<KnowledgeCategoryOut>(`/knowledge/categories/${categoryId}`, { title })
    return data
  },

  deleteCategory: async (categoryId: string): Promise<void> => {
    await apiClient.delete(`/knowledge/categories/${categoryId}`)
  },

  // Documents & Versions
  listDocuments: async (params: ListDocumentsParams = {}): Promise<KnowledgeDocumentListResponse> => {
    const p: Record<string, string | number | boolean> = {}
    if (params.category_id) p.category_id = params.category_id
    if (params.status) p.status = params.status
    if (params.search) p.search = params.search
    if (params.active_only) p.active_only = params.active_only
    if (params.offset !== undefined) p.offset = params.offset
    if (params.limit !== undefined) p.limit = params.limit
    const { data } = await apiClient.get<KnowledgeDocumentListResponse>('/knowledge/documents', { params: p })
    return data
  },

  getDocument: async (docId: string): Promise<KnowledgeDocumentDetailOut> => {
    const { data } = await apiClient.get<KnowledgeDocumentDetailOut>(`/knowledge/documents/${docId}`)
    return data
  },

  createDocument: async (input: UploadDocumentInput): Promise<KnowledgeDocumentDetailOut> => {
    const fd = new FormData()
    fd.append('knowledge_category_id', input.knowledge_category_id)
    fd.append('title', input.title)
    if (input.effective_date) fd.append('effective_date', input.effective_date)
    if (input.expiry_date) fd.append('expiry_date', input.expiry_date)
    fd.append('file', input.file)
    const { data } = await apiClient.post<KnowledgeDocumentDetailOut>('/knowledge/documents', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return data
  },

  updateDocumentCategory: async (docId: string, knowledgeCategoryId: string): Promise<void> => {
    await apiClient.patch(`/knowledge/documents/${docId}`, {
      knowledge_category_id: knowledgeCategoryId,
    })
  },

  deleteDocument: async (docId: string): Promise<void> => {
    await apiClient.delete(`/knowledge/documents/${docId}`)
  },

  uploadVersion: async (docId: string, input: UploadVersionInput): Promise<KnowledgeVersionDetailOut> => {
    const fd = new FormData()
    fd.append('title', input.title)
    if (input.effective_date) fd.append('effective_date', input.effective_date)
    if (input.expiry_date) fd.append('expiry_date', input.expiry_date)
    fd.append('file', input.file)
    const { data } = await apiClient.post<KnowledgeVersionDetailOut>(
      `/knowledge/documents/${docId}/versions`,
      fd,
      { headers: { 'Content-Type': 'multipart/form-data' } },
    )
    return data
  },

  updateVersion: async (versionId: string, body: UpdateVersionInput): Promise<KnowledgeVersionDetailOut> => {
    const { data } = await apiClient.patch<KnowledgeVersionDetailOut>(`/knowledge/versions/${versionId}`, body)
    return data
  },

  deleteVersion: async (versionId: string): Promise<void> => {
    await apiClient.delete(`/knowledge/versions/${versionId}`)
  },

  retryIngestVersion: async (versionId: string): Promise<DocumentContentOut> => {
    const { data } = await apiClient.post<DocumentContentOut>(`/knowledge/versions/${versionId}/retry-ingest`)
    return data
  },

  // Semantic Search
  search: async (params: SearchKnowledgeParams): Promise<KnowledgeSearchResponse> => {
    const p: Record<string, string | number | boolean> = { q: params.q }
    if (params.category_id) p.category_id = params.category_id
    if (params.active_only !== undefined) p.active_only = params.active_only
    if (params.top_k !== undefined) p.top_k = params.top_k
    const { data } = await apiClient.get<KnowledgeSearchResponse>('/knowledge/search', { params: p })
    return data
  },
}
