import type { EnrichedCitationOut, EnrichedEvidenceOut } from '@shared/index'
import { ChevronDown, ChevronRight, ExternalLink } from 'lucide-react'
import { useMemo, useState } from 'react'
import { buildNumberedCitations, getCitationKey } from './citationUtils'

export interface EvidenceCitationPanelProps {
  evidences: EnrichedEvidenceOut[]
  onSelectCitation: (citation: EnrichedCitationOut) => void
}

function citationLabel(c: EnrichedCitationOut): string {
  if (c.source_type === 'EXTERNAL_RECORD') {
    return `🏦 ${c.system_code ?? 'EXTERNAL'}${c.lookup_key ? ` (${c.lookup_key})` : ''}`
  }
  const page = c.page_number ? ` · Trang ${c.page_number}` : ''
  return `📄 ${c.doc_title ?? 'Tài liệu'}${page}`
}

function ScopeBadge({ citation }: { citation: EnrichedCitationOut }) {
  if (citation.source_type !== 'DOCUMENT_CHUNK') return null
  const isKnowledge = citation.source_scope === 'KNOWLEDGE'
  return (
    <span
      className={`rounded px-1 py-0.5 text-[9px] font-semibold ${
        isKnowledge ? 'bg-sky-100 text-sky-800' : 'bg-emerald-100 text-emerald-800'
      }`}
    >
      {isKnowledge ? 'Quy định' : 'Hồ sơ vay'}
    </span>
  )
}

export function EvidenceCitationPanel({ evidences, onSelectCitation }: EvidenceCitationPanelProps) {
  const [expanded, setExpanded] = useState(false)
  const numbered = useMemo(() => buildNumberedCitations(evidences), [evidences])
  const numberByKey = useMemo(
    () => new Map(numbered.map((n) => [getCitationKey(n.citation), n.number])),
    [numbered],
  )

  if (evidences.length === 0) return null

  return (
    <div className="space-y-2 rounded-xl border border-line/80 bg-surface/60 px-3 py-2.5">
      {numbered.length > 0 && (
        <div className="flex flex-wrap gap-1.5" aria-label="Nguồn trích dẫn">
          {numbered.map(({ number, citation }) => (
            <button
              key={number}
              type="button"
              onClick={() => onSelectCitation(citation)}
              title={citation.quote_snippet}
              className="inline-flex max-w-full items-center gap-1.5 rounded-lg border border-line bg-surface-elevated px-2 py-1 text-[11px] font-medium text-heading hover:border-accent/60 hover:bg-champagne-light/50 cursor-pointer"
            >
              <span className="font-semibold text-accent">[{number}]</span>
              <span className="truncate">{citationLabel(citation)}</span>
              <ScopeBadge citation={citation} />
            </button>
          ))}
        </div>
      )}

      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className="inline-flex items-center gap-1 text-[11px] font-medium text-muted hover:text-heading cursor-pointer"
      >
        {expanded ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
        Xem {evidences.length} nhận định &amp; trích dẫn nguyên văn
      </button>

      {expanded && (
        <ul className="space-y-2.5">
          {evidences.map((evidence) => {
            const confidence =
              typeof evidence.confidence_score === 'number'
                ? Math.round(Math.max(0, Math.min(1, evidence.confidence_score)) * 100)
                : null
            return (
              <li
                key={evidence.evidence_id}
                className="space-y-1.5 rounded-lg border border-line/70 bg-surface-elevated p-2.5 text-xs"
              >
                <p className="leading-relaxed text-heading">{evidence.extracted_content}</p>
                {evidence.reasoning_notes && (
                  <p className="leading-relaxed text-muted">{evidence.reasoning_notes}</p>
                )}
                {confidence !== null && (
                  <div className="flex items-center gap-2 text-[10px] text-muted">
                    <span>Độ tin cậy</span>
                    <div className="h-1.5 w-24 overflow-hidden rounded-full bg-line/60">
                      <div className="h-full bg-accent" style={{ width: `${confidence}%` }} />
                    </div>
                    <span>{confidence}%</span>
                  </div>
                )}
                {evidence.citations.map((citation) => {
                  const n = numberByKey.get(getCitationKey(citation))
                  return (
                    <div
                      key={citation.citation_id}
                      className="space-y-1 border-l-2 border-accent/50 pl-2"
                    >
                      <p className="italic leading-relaxed text-body">“{citation.quote_snippet}”</p>
                      <button
                        type="button"
                        onClick={() => onSelectCitation(citation)}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-accent hover:underline cursor-pointer"
                      >
                        <ExternalLink className="h-3 w-3" />
                        {n ? `[${n}] ` : ''}
                        {citation.source_type === 'EXTERNAL_RECORD'
                          ? 'Xem bản ghi gốc'
                          : `Mở file gốc${citation.page_number ? ` trang ${citation.page_number}` : ''}`}
                      </button>
                    </div>
                  )
                })}
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
