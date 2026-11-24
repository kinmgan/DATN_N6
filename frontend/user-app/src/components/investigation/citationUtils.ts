import type { EnrichedCitationOut, EnrichedEvidenceOut } from '@shared/index'
import type { SidePanelTarget } from '@/components/workspace/WorkspaceSidePanel'

export interface NumberedCitation {
  number: number
  citation: EnrichedCitationOut
}

/** Khóa nhận diện duy nhất một nguồn (cùng chunk / cùng bản ghi CIC-T24 chỉ đánh số 1 lần) */
export function getCitationKey(citation: EnrichedCitationOut): string {
  if (citation.source_type === 'EXTERNAL_RECORD') {
    return `E:${citation.external_query_record_id ?? citation.citation_id}`
  }
  return `D:${citation.chunk_id ?? citation.citation_id}`
}

/** Gom & đánh số thứ tự duy nhất [1], [2], ... theo thứ tự xuất hiện trong lượt trả lời */
export function buildNumberedCitations(
  evidences: EnrichedEvidenceOut[] | undefined | null,
): NumberedCitation[] {
  const seen = new Map<string, NumberedCitation>()
  for (const evidence of evidences ?? []) {
    for (const citation of evidence.citations) {
      const key = getCitationKey(citation)
      if (!seen.has(key)) {
        seen.set(key, { number: seen.size + 1, citation })
      }
    }
  }
  return Array.from(seen.values())
}

export function citationToSidePanelTarget(
  citation: EnrichedCitationOut,
): SidePanelTarget | null {
  if (citation.source_type === 'EXTERNAL_RECORD') {
    if (!citation.external_query_record_id) return null
    return { kind: 'EXTERNAL_RECORD', recordId: citation.external_query_record_id }
  }
  if (!citation.content_id) return null
  return {
    kind: 'DOCUMENT_CHUNK',
    contentId: citation.content_id,
    docTitle: citation.doc_title ?? 'Tài liệu',
    documentType: citation.document_type ?? null,
    sourceScope: citation.source_scope ?? 'WORKSPACE',
    pageNumber: citation.page_number ?? 1,
    chunkId: citation.chunk_id ?? null,
    boundingBoxes: citation.bounding_boxes ?? null,
    quoteSnippet: citation.quote_snippet,
  }
}
