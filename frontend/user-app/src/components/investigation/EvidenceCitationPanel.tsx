import type { EnrichedCitationOut, EnrichedEvidenceOut } from '@shared/index'
import { ChevronDown, ChevronRight, ExternalLink } from 'lucide-react'
import { useMemo, useState } from 'react'
import { buildNumberedCitations, getCitationKey } from './citationUtils'

export interface EvidenceCitationPanelProps {
  evidences: EnrichedEvidenceOut[]
  onSelectCitation: (citation: EnrichedCitationOut) => void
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
    <div
      className={
        expanded
          ? 'rounded-xl border border-line/70 bg-surface/60 px-4 py-3'
          : 'px-1'
      }
    >
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className="inline-flex items-center gap-1.5 text-xs font-medium text-muted hover:text-heading transition-colors cursor-pointer"
      >
        {expanded ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
        <span>Xem {evidences.length} nhận định &amp; trích dẫn nguyên văn</span>
      </button>

      {expanded && (
        <ul className="mt-2.5 divide-y divide-line/60 border-t border-line/50">
          {evidences.map((evidence) => {
            const confidence =
              typeof evidence.confidence_score === 'number'
                ? Math.round(Math.max(0, Math.min(1, evidence.confidence_score)) * 100)
                : null
            return (
              <li
                key={evidence.evidence_id}
                className="py-3 first:pt-2.5 last:pb-0.5 space-y-2 text-[13px]"
              >
                <p className="leading-relaxed text-heading text-justify">
                  {evidence.extracted_content}
                </p>
                {evidence.reasoning_notes && (
                  <p className="leading-relaxed text-muted text-justify">
                    {evidence.reasoning_notes}
                  </p>
                )}
                {confidence !== null && (
                  <div className="flex items-center gap-2 text-[11px] text-muted">
                    <span>Độ tin cậy</span>
                    <div className="h-1.5 w-24 overflow-hidden rounded-full bg-line/60">
                      <div className="h-full bg-accent" style={{ width: `${confidence}%` }} />
                    </div>
                    <span className="font-medium text-body">{confidence}%</span>
                  </div>
                )}
                {evidence.citations.length > 0 && (
                  <div className="space-y-2 pt-0.5">
                    {evidence.citations.map((citation) => {
                      const n = numberByKey.get(getCitationKey(citation))
                      return (
                        <div
                          key={citation.citation_id}
                          className="space-y-1 border-l-2 border-accent/50 pl-3"
                        >
                          <p className="italic leading-relaxed text-body text-justify">
                            “{citation.quote_snippet}”
                          </p>
                          <button
                            type="button"
                            onClick={() => onSelectCitation(citation)}
                            className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline cursor-pointer"
                          >
                            <ExternalLink className="h-3 w-3" />
                            <span>
                              {n ? `[${n}] ` : ''}
                              {citation.source_type === 'EXTERNAL_RECORD'
                                ? 'Xem bản ghi gốc'
                                : `Mở file gốc${citation.page_number ? ` trang ${citation.page_number}` : ''}`}
                            </span>
                          </button>
                        </div>
                      )
                    })}
                  </div>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
