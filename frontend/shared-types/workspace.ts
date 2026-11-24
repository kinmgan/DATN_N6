import type { DocumentProcessingStatus, WorkspaceStatus } from './enums'

export interface WorkspaceOut {
  workspace_id: string
  credit_application_id: string
  title: string
  status: WorkspaceStatus
  created_at: string
}

export interface ThreadOut {
  thread_id: string
  workspace_id: string
  title: string | null
  created_at: string
  updated_at: string
}

export interface WorkspaceBookmarkOut {
  bookmark_id: string
  turn_id: string
  thread_id: string
  thread_title: string | null
  user_query: string
  final_answer: string | null
  note: string | null
  created_at: string
}


export type DocumentScope = 'WORKSPACE' | 'KNOWLEDGE'

export interface WorkspaceDocumentItemOut {
  doc_id: string
  content_id?: string | null
  doc_title: string
  document_type?: string | null
  source_scope: DocumentScope
  mime_type?: string | null
  file_size_bytes?: number | null
  page_count?: number | null
  status?: DocumentProcessingStatus | null
  version_number?: number | null
  effective_date?: string | null
  synced_at?: string | null
}

export interface WorkspaceDocumentListResponse {
  workspace_id: string
  workspace_documents: WorkspaceDocumentItemOut[]
  knowledge_documents: WorkspaceDocumentItemOut[]
}

export interface WorkspaceDocumentSearchHitOut {
  chunk_id: string
  content_id: string
  doc_id: string
  doc_title: string
  document_type?: string | null
  source_scope: DocumentScope
  page_number?: number | null
  paragraph_index?: number | null
  chunk_text: string
  bounding_boxes?: Array<Record<string, unknown>> | null
  distance?: number | null
}

export interface WorkspaceDocumentSearchResponse {
  query: string
  scope: 'all' | 'workspace' | 'knowledge'
  total_found: number
  results: WorkspaceDocumentSearchHitOut[]
}

export interface WorkspaceChunkItemOut {
  chunk_id: string
  content_id: string
  page_number?: number | null
  paragraph_index?: number | null
  chunk_text: string
  bounding_boxes?: Array<Record<string, unknown>> | null
}

export interface WorkspaceDocumentChunksOut {
  content_id: string
  doc_id: string
  doc_title: string
  document_type?: string | null
  source_scope: DocumentScope
  mime_type?: string | null
  page_count?: number | null
  has_physical_file: boolean
  chunks: WorkspaceChunkItemOut[]
}
