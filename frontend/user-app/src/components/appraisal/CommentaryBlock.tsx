import type { AppraisalSectionView, EnrichedCitationOut } from '@shared/index'
import { buildCitationIdMap, buildNumberedCitations } from '@/components/investigation/citationUtils'
import { type CitationRenderContext, renderMarkdownContent } from '@/components/conversation/markdownRenderer'
import { DisabledNotice, PreviouslyDisabledBadge } from './SectionTable'
import type { AppraisalFieldView } from '@shared/index'

interface CommentaryBlockProps {
  section: AppraisalSectionView
  onSelectCitation: (citation: EnrichedCitationOut) => void
}

export function CommentaryBlock({ section, onSelectCitation }: CommentaryBlockProps) {
  const commentary = section.commentary
  if (!commentary) return null

  if (commentary.disabled) {
    const stub = section.fields.find((f) => f.field_id === commentary.field_id)
    if (stub) return <DisabledNotice field={{ ...stub, name: 'Nhận xét' } as AppraisalFieldView} />
    return null
  }
  if (!commentary.answer) return null

  const numbered = buildNumberedCitations(commentary.evidences)
  const citeCtx: CitationRenderContext = {
    byNumber: new Map(numbered.map((n) => [n.number, n.citation])),
    byId: buildCitationIdMap(numbered),
    onSelect: onSelectCitation,
  }
  const sourceCount = section.section_evidences.reduce((n, e) => n + e.citations.length, 0)

  return (
    <div className="space-y-2">
      <PreviouslyDisabledBadge info={commentary.previously_disabled} />
      <div className="border-l-2 border-[#123A4D]/35 bg-white rounded-r-lg px-4 py-2.5 text-sm text-slate-700">
        {renderMarkdownContent(commentary.answer, citeCtx)}
      </div>
      {sourceCount > 0 && (
        <details className="text-xs text-slate-500 appraisal-noprint">
          <summary className="cursor-pointer select-none">Nguồn của mục ({sourceCount})</summary>
          <ul className="mt-1.5 space-y-1">
            {section.section_evidences.flatMap((e) =>
              e.citations.map((c) => (
                <li key={c.citation_id}>
                  <button
                    type="button"
                    onClick={() => onSelectCitation(c)}
                    className="text-left hover:underline text-body cursor-pointer"
                  >
                    {c.source_type === 'EXTERNAL_RECORD'
                      ? (c.system_name ?? c.system_code ?? 'Hệ thống ngoài')
                      : (c.doc_title ?? 'Tài liệu')}
                    {c.page_number ? ` · tr. ${c.page_number}` : ''} — {c.quote_snippet.slice(0, 90)}
                  </button>
                </li>
              )),
            )}
          </ul>
        </details>
      )}
    </div>
  )
}
