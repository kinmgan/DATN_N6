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

export interface OcrSummaryOut {
  confidence: number | null
  page_count: number
  ocr_pages: number
  rotated_pages: number[]
  review_pages: number[]
}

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
  ocr_summary?: OcrSummaryOut | null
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

export type OcrMediaKind = 'pdf' | 'image' | 'other'

export type OcrReviewReason =
  | 'LOW_CONFIDENCE'
  | 'MANY_DROPPED_LINES'
  | 'PAGE_SKIPPED'
  | 'OCR_WARNING'

export interface OcrTableCellOut {
  row: number
  col: number
  row_span: number
  col_span: number
  text: string
  bbox: Record<string, number> | null
}

export interface OcrTableOut {
  n_rows: number
  n_cols: number
  source: string
  cells: OcrTableCellOut[]
}

export interface OcrBlockOut {
  block_id: string
  type: 'text' | 'table'
  paragraph_index: number
  source: string
  text: string
  confidence: number | null
  bbox_norm: [number, number, number, number] | null
  table: OcrTableOut | null
}

export interface OcrPageOut {
  page_number: number
  width: number | null
  height: number | null
  extraction: 'text_layer' | 'ocr' | 'plain' | 'word' | 'skipped'
  warnings: string[]
  rotation_applied: number | null
  confidence: number | null
  kept_lines: number | null
  dropped_lines: number | null
  needs_review: boolean | null
  review_reasons: OcrReviewReason[] | null
  blocks: OcrBlockOut[]
}

export interface WorkspaceDocumentOcrPageResponse {
  content_id: string
  available: boolean
  media_kind: OcrMediaKind
  review_confidence_threshold: number
  ocr_summary: OcrSummaryOut | null
  schema_version: string | null
  page_count: number | null
  page: OcrPageOut | null
}
