import type {
  ThreadOut,
  WorkspaceBookmarkOut,
  WorkspaceDocumentChunksOut,
  WorkspaceDocumentListResponse,
  WorkspaceDocumentOcrPageResponse,
  WorkspaceDocumentSearchResponse,
  WorkspaceOut,
} from '@shared/index'
import { apiClient } from '@/lib/api-client'

export interface PaginationParams {
  offset?: number
  limit?: number
}

export interface PaginatedListResult<T> {
  items: T[]
  total: number
}

function parseTotalCountHeader(
  headerValue: unknown,
  itemsCount: number,
  offset = 0,
): number {
  if (headerValue !== undefined && headerValue !== null && headerValue !== '') {
    const parsed = Number(headerValue)
    if (Number.isFinite(parsed) && parsed >= 0) {
      return parsed
    }
  }
  return offset + itemsCount
}

export const workspaceService = {
  async listWorkspaces(): Promise<WorkspaceOut[]> {
    const { data } = await apiClient.get<WorkspaceOut[]>('/workspaces')
    return data
  },

  async getWorkspace(workspaceId: string): Promise<WorkspaceOut> {
    const { data } = await apiClient.get<WorkspaceOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}`,
    )
    return data
  },

  async listThreads(
    workspaceId: string,
    params?: PaginationParams,
  ): Promise<PaginatedListResult<ThreadOut>> {
    const response = await apiClient.get<ThreadOut[]>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads`,
      { params },
    )
    const items = response.data
    const total = parseTotalCountHeader(
      response.headers['x-total-count'],
      items.length,
      params?.offset ?? 0,
    )
    return { items, total }
  },

  async listBookmarks(
    workspaceId: string,
    params?: PaginationParams,
  ): Promise<PaginatedListResult<WorkspaceBookmarkOut>> {
    const response = await apiClient.get<WorkspaceBookmarkOut[]>(
      `/workspaces/${encodeURIComponent(workspaceId)}/bookmarks`,
      { params },
    )
    const items = response.data
    const total = parseTotalCountHeader(
      response.headers['x-total-count'],
      items.length,
      params?.offset ?? 0,
    )
    return { items, total }
  },

  async listDocuments(workspaceId: string): Promise<WorkspaceDocumentListResponse> {
    const { data } = await apiClient.get<WorkspaceDocumentListResponse>(
      `/workspaces/${encodeURIComponent(workspaceId)}/documents`,
    )
    return data
  },

  async searchDocuments(
    workspaceId: string,
    params: {
      q: string
      scope?: 'all' | 'workspace' | 'knowledge'
      doc_id?: string
      top_k?: number
    },
  ): Promise<WorkspaceDocumentSearchResponse> {
    const { data } = await apiClient.get<WorkspaceDocumentSearchResponse>(
      `/workspaces/${encodeURIComponent(workspaceId)}/documents/search`,
      { params },
    )
    return data
  },

  async getDocumentChunks(
    workspaceId: string,
    contentId: string,
  ): Promise<WorkspaceDocumentChunksOut> {
    const { data } = await apiClient.get<WorkspaceDocumentChunksOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/documents/${encodeURIComponent(contentId)}/chunks`,
    )
    return data
  },

  /** Kết quả OCR của 1 trang (khối, bảng, điểm tin cậy). */
  async getDocumentOcrPage(
    workspaceId: string,
    contentId: string,
    page: number,
  ): Promise<WorkspaceDocumentOcrPageResponse> {
    const { data } = await apiClient.get<WorkspaceDocumentOcrPageResponse>(
      `/workspaces/${encodeURIComponent(workspaceId)}/documents/${encodeURIComponent(contentId)}/ocr`,
      { params: { page } },
    )
    return data
  },

  /** Lấy ảnh trang của 1 trang PDF gốc (kèm JWT). Caller chịu trách nhiệm URL.revokeObjectURL. */
  async fetchRenderedPageBlob(
    workspaceId: string,
    contentId: string,
    pageNumber: number,
    dpi?: number,
    fmt: 'jpeg' | 'png' = 'jpeg',
  ): Promise<{
    objectUrl: string
    pageWidth: number
    pageHeight: number
    totalPages: number
  }> {
    const response = await apiClient.get<Blob>(
      `/workspaces/${encodeURIComponent(workspaceId)}/documents/${encodeURIComponent(contentId)}/pages/${pageNumber}/render`,
      { params: { ...(dpi ? { dpi } : {}), fmt }, responseType: 'blob' },
    )
    const num = (name: string) => {
      const value = Number(response.headers[name])
      return Number.isFinite(value) ? value : 0
    }
    return {
      objectUrl: URL.createObjectURL(response.data),
      pageWidth: num('x-page-width'),
      pageHeight: num('x-page-height'),
      totalPages: num('x-total-pages'),
    }
  },

  /** Tạo Blob URL của file gốc để mở tab mới. Caller chịu trách nhiệm revoke. */
  async fetchRawDocumentBlob(workspaceId: string, contentId: string): Promise<string> {
    const response = await apiClient.get<Blob>(
      `/workspaces/${encodeURIComponent(workspaceId)}/documents/${encodeURIComponent(contentId)}/file`,
      { responseType: 'blob' },
    )
    return URL.createObjectURL(response.data)
  },

  /** Đọc nội dung văn bản gốc cho tệp `text/*` (Markdown, plain text, CSV); trả về `isText: false` nếu là nhị phân. */
  async fetchRawDocumentText(
    workspaceId: string,
    contentId: string,
  ): Promise<{ isText: boolean; mimeType: string; text: string | null }> {
    const response = await apiClient.get<Blob>(
      `/workspaces/${encodeURIComponent(workspaceId)}/documents/${encodeURIComponent(contentId)}/file`,
      { responseType: 'blob' },
    )
    const rawHeader = String(response.headers['content-type'] ?? response.data.type ?? '')
    const mimeType = rawHeader.split(';', 1)[0].trim().toLowerCase()
    if (!mimeType.startsWith('text/')) {
      return { isText: false, mimeType, text: null }
    }
    const text = await response.data.text()
    return { isText: true, mimeType, text }
  },
}

