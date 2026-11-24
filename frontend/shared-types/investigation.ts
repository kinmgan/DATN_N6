export type CitationSourceType = 'DOCUMENT_CHUNK' | 'EXTERNAL_RECORD'

export type CitationSourceScope = 'WORKSPACE' | 'KNOWLEDGE'

export interface BoundingBoxOut {
  page?: number | null
  x0: number
  y0: number
  x1: number
  y1: number
  page_width: number
  page_height: number
  type?: string | null
}

export interface EnrichedCitationOut {
  citation_id: string
  evidence_id: string
  source_type: CitationSourceType
  quote_snippet: string
  // DOCUMENT_CHUNK
  chunk_id?: string | null
  content_id?: string | null
  doc_id?: string | null
  doc_title?: string | null
  document_type?: string | null
  source_scope?: CitationSourceScope | null
  page_number?: number | null
  paragraph_index?: number | null
  bounding_boxes?: Array<Record<string, unknown>> | null
  chunk_text?: string | null
  // EXTERNAL_RECORD
  external_query_record_id?: string | null
  system_code?: string | null
  system_name?: string | null
  lookup_key?: string | null
  queried_at?: string | null
  start_date?: string | null
  end_date?: string | null
  response_status?: string | null
}

export interface EnrichedEvidenceOut {
  evidence_id: string
  run_id: string
  extracted_content: string
  reasoning_notes?: string | null
  confidence_score?: number | null
  citations: EnrichedCitationOut[]
}
