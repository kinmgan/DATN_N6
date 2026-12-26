import type {
  AppraisalCell,
  AppraisalDocNode,
  AppraisalFieldView,
  AppraisalPageDetail,
  AppraisalSectionView,
  AppraisalStage,
} from '@shared/index'
import { Fragment, type ReactNode } from 'react'
import {
  type CitationRenderContext,
  renderMarkdownContent,
} from '@/components/conversation/markdownRenderer'
import { buildCitationIdMap, buildNumberedCitations } from '@/components/investigation/citationUtils'
import { CONCLUSION_DECISION_META, type ConclusionDecision } from './AnalystConclusionNodeView'
import { STAGE_STYLE, formatDateTime, formatPeriod } from './appraisalUtils'

export interface AppraisalPrintGroup {
  stage: AppraisalStage | null
  pages: AppraisalPageDetail[]
}

export interface AppraisalPrintData {
  workspaceTitle: string
  printedAt: string
  printedBy: string
  stages: AppraisalStage[]
  groups: AppraisalPrintGroup[]
}

function splitFieldCode(name: string): { code: string | null; label: string } {
  const match = /^([A-Z]{1,3}\d{2,3})\s+(.+)$/.exec(name.trim())
  if (!match) return { code: null, label: name }
  return { code: match[1], label: match[2] }
}

function cellAt(
  field: AppraisalFieldView,
  period: string | null,
  rowIndex: number | null,
): AppraisalCell | undefined {
  return field.cells.find((c) => c.period === period && c.row_index === rowIndex)
}

function renderCellDisplay(cell: AppraisalCell | undefined): ReactNode {
  if (!cell) {
    return <span className="text-slate-300">—</span>
  }
  if (cell.formula?.reason) {
    return <span className="text-slate-400 italic text-[11.5px]">Không tính được</span>
  }
  if (cell.display === null || cell.display === '') {
    return <span className="text-slate-400 italic text-[11.5px]">Không có</span>
  }
  return <span className="text-slate-900 font-medium">{cell.display}</span>
}

function renderInlineMarks(node: AppraisalDocNode, key: string): ReactNode {
  let content: ReactNode = node.text ?? ''
  const marks = node.marks ?? []
  for (let i = 0; i < marks.length; i += 1) {
    const mark = marks[i]
    switch (mark.type) {
      case 'bold':
        content = <strong key={`${key}-b-${i}`}>{content}</strong>
        break
      case 'italic':
        content = <em key={`${key}-i-${i}`}>{content}</em>
        break
      case 'underline':
        content = <u key={`${key}-u-${i}`}>{content}</u>
        break
      case 'link': {
        const href = typeof mark.attrs?.href === 'string' ? mark.attrs.href : '#'
        content = (
          <a key={`${key}-a-${i}`} href={href} className="text-[#123A4D] underline underline-offset-2">
            {content}
          </a>
        )
        break
      }
      default:
        break
    }
  }
  return <Fragment key={key}>{content}</Fragment>
}

function renderRichChildren(nodes: AppraisalDocNode[] | undefined, prefix: string): ReactNode {
  if (!nodes || nodes.length === 0) return null
  return nodes.map((child, idx) => renderRichNode(child, `${prefix}-${idx}`))
}

function isEmptyParagraph(node: AppraisalDocNode): boolean {
  if (node.type !== 'paragraph') return false
  if (!node.content || node.content.length === 0) return true
  return node.content.every((c) => c.type === 'text' && !(c.text ?? '').trim())
}

function renderRichNode(node: AppraisalDocNode, key: string): ReactNode {
  if (node.attrs?.hidden === true) return null

  switch (node.type) {
    case 'text':
      return renderInlineMarks(node, key)
    case 'hardBreak':
      return <br key={key} />
    case 'paragraph': {
      if (isEmptyParagraph(node)) return null
      return (
        <p key={key} className="text-[12.5px] leading-[1.65] text-slate-800 my-1.5">
          {renderRichChildren(node.content, key)}
        </p>
      )
    }
    case 'heading': {
      const level = Number(node.attrs?.level ?? 2)
      if (level <= 2) {
        return (
          <h4
            key={key}
            className="text-[14px] font-semibold text-slate-900 mt-4 mb-1.5 break-after-avoid"
          >
            {renderRichChildren(node.content, key)}
          </h4>
        )
      }
      return (
        <h5
          key={key}
          className="text-[13px] font-semibold text-slate-800 mt-3 mb-1 break-after-avoid"
        >
          {renderRichChildren(node.content, key)}
        </h5>
      )
    }
    case 'bulletList':
      return (
        <ul key={key} className="list-disc pl-5 my-1.5 space-y-1 text-[12.5px] leading-[1.6] text-slate-800">
          {renderRichChildren(node.content, key)}
        </ul>
      )
    case 'orderedList':
      return (
        <ol key={key} className="list-decimal pl-5 my-1.5 space-y-1 text-[12.5px] leading-[1.6] text-slate-800">
          {renderRichChildren(node.content, key)}
        </ol>
      )
    case 'listItem':
      return <li key={key}>{renderRichChildren(node.content, key)}</li>
    case 'blockquote':
      return (
        <blockquote
          key={key}
          className="border-l-2 border-slate-300 pl-3 my-2 text-[12.5px] italic text-slate-600"
        >
          {renderRichChildren(node.content, key)}
        </blockquote>
      )
    case 'horizontalRule':
      return <hr key={key} className="my-3 border-slate-200" />
    case 'analystConclusion': {
      const attrs = node.attrs ?? {}
      const dec = attrs.decision
      const meta =
        dec === 'APPROVE' || dec === 'CONDITIONAL' || dec === 'REJECT'
          ? CONCLUSION_DECISION_META[dec as ConclusionDecision]
          : null
      const amount = typeof attrs.amount === 'string' ? attrs.amount.trim() : ''
      const term = typeof attrs.term === 'string' ? attrs.term.trim() : ''
      const conditions = typeof attrs.conditions === 'string' ? attrs.conditions.trim() : ''
      const rationale = typeof attrs.rationale === 'string' ? attrs.rationale.trim() : ''
      return (
        <div
          key={key}
          className="my-3 rounded-lg border border-slate-300 bg-slate-50/50 p-3.5 break-inside-avoid"
        >
          <div className="flex items-center justify-between gap-2 pb-2 mb-2 border-b border-slate-200">
            <h4 className="text-[13.5px] font-semibold text-slate-900">Kết luận của chuyên viên</h4>
            {meta && (
              <span className={`text-[11px] font-semibold rounded-full border px-2 py-0.5 ${meta.badge}`}>
                {meta.label}
              </span>
            )}
          </div>
          <dl className="space-y-1.5 text-[12.5px] leading-[1.6] text-slate-800">
            {amount && (
              <div>
                <dt className="inline font-semibold text-slate-700">Số tiền đề xuất: </dt>
                <dd className="inline">{amount}</dd>
              </div>
            )}
            {term && (
              <div>
                <dt className="inline font-semibold text-slate-700">Thời hạn vay: </dt>
                <dd className="inline">{term}</dd>
              </div>
            )}
            {conditions && (
              <div>
                <dt className="inline font-semibold text-slate-700">Điều kiện đi kèm: </dt>
                <dd className="inline whitespace-pre-line">{conditions}</dd>
              </div>
            )}
            {rationale && (
              <div>
                <dt className="inline font-semibold text-slate-700">Lý do chính: </dt>
                <dd className="inline whitespace-pre-line">{rationale}</dd>
              </div>
            )}
          </dl>
        </div>
      )
    }
    default:
      return null
  }
}

function PrintSectionTable({ section }: { section: AppraisalSectionView }) {
  const fields = section.fields.filter((f) => f.source_type !== 'COMMENTARY' && !f.disabled)
  if (fields.length === 0) return null

  const thClass =
    'px-3 py-2 text-left text-[10.5px] font-semibold uppercase tracking-wider text-slate-500 bg-slate-50 border-b border-slate-200'
  const tdClass = 'px-3 py-2 align-top text-[12px] leading-[1.55] text-slate-700 break-words'

  if (section.layout === 'LIST') {
    if (section.row_count === 0) {
      return <p className="text-[11.5px] text-slate-400 italic px-3.5 py-2.5">Chưa có dòng dữ liệu.</p>
    }
    return (
      <table className="w-full border-collapse appraisal-print-table">
        <thead>
          <tr>
            <th className={`${thClass} w-8 text-center`}>#</th>
            {fields.map((f) => {
              const { code, label } = splitFieldCode(f.name)
              return (
                <th key={f.field_id} className={thClass}>
                  {code && <span className="font-mono text-[10px] mr-1 text-slate-500">{code}</span>}
                  {label}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {Array.from({ length: section.row_count }, (_, rowIdx) => (
            <tr key={rowIdx}>
              <td className={`${tdClass} text-center text-slate-400 tabular-nums`}>{rowIdx + 1}</td>
              {fields.map((f) => (
                <td key={f.field_id} className={tdClass}>
                  {renderCellDisplay(cellAt(f, null, rowIdx))}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    )
  }

  const isPeriod = section.layout === 'PERIOD'
  const periods = isPeriod ? section.periods : [null]

  return (
    <table className={`w-full border-collapse appraisal-print-table ${!isPeriod ? 'table-fixed' : ''}`}>
      {isPeriod && (
        <thead>
          <tr>
            <th className={thClass}>Chỉ tiêu</th>
            {periods.map((p) => (
              <th key={p} className={`${thClass} text-right tabular-nums`}>
                {formatPeriod(p as string)}
              </th>
            ))}
          </tr>
        </thead>
      )}
      <tbody className="divide-y divide-slate-100">
        {fields.map((f) => {
          const { code, label } = splitFieldCode(f.name)
          return (
            <tr key={f.field_id}>
              <td className={`${tdClass} font-medium text-slate-800 ${!isPeriod ? 'w-[40%]' : ''}`}>
                <span className="inline-flex items-baseline gap-1.5">
                  {code && (
                    <span className="font-mono text-[10px] font-semibold rounded bg-slate-100 border border-slate-200 px-1 py-0.2 text-slate-600 shrink-0">
                      {code}
                    </span>
                  )}
                  <span className={f.deleted ? 'line-through text-slate-400' : ''}>{label}</span>
                </span>
              </td>
              {periods.map((p) => (
                <td
                  key={p ?? 'single'}
                  className={`${tdClass} ${
                    isPeriod
                      ? 'text-right tabular-nums'
                      : 'w-[60%] [overflow-wrap:anywhere] text-left'
                  }`}
                >
                  {renderCellDisplay(cellAt(f, p, null))}
                </td>
              ))}
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function PrintSectionBlock({ section }: { section: AppraisalSectionView }) {
  const hasVisibleFields = section.fields.some((f) => f.source_type !== 'COMMENTARY' && !f.disabled)
  const commentary = section.commentary
  const hasCommentary = Boolean(commentary && !commentary.disabled && commentary.answer)

  let commentaryNode: ReactNode = null
  if (hasCommentary && commentary?.answer) {
    const numbered = buildNumberedCitations(commentary.evidences)
    const citeCtx: CitationRenderContext = {
      byNumber: new Map(numbered.map((n) => [n.number, n.citation])),
      byId: buildCitationIdMap(numbered),
      onSelect: () => {},
    }
    commentaryNode = (
      <div className="px-3.5 py-2.5 border-t border-slate-100 bg-slate-50/40">
        <div className="border-l-2 border-[#123A4D]/45 pl-3 text-[12px] leading-[1.6] text-slate-700 appraisal-print-markdown">
          {renderMarkdownContent(commentary.answer, citeCtx)}
        </div>
      </div>
    )
  }

  return (
    <section className="rounded-lg border border-slate-200 bg-white overflow-hidden">
      <div className="px-3.5 py-2 bg-slate-50 border-b border-slate-200/90 flex items-center justify-between gap-2 break-after-avoid">
        <h4 className="text-[13px] font-semibold tracking-tight text-[#0F2D3B]">
          {section.title}
        </h4>
        {section.status === 'NOT_GENERATED' && (
          <span className="text-[10.5px] font-medium text-slate-400">Chưa sinh nội dung</span>
        )}
      </div>

      {hasVisibleFields && <PrintSectionTable section={section} />}
      {commentaryNode}

      {!hasVisibleFields && !hasCommentary && (
        <p className="px-3.5 py-2.5 text-[11.5px] italic text-slate-400">
          Chưa có dữ liệu cho mục này.
        </p>
      )}
    </section>
  )
}

function stageBadgeClasses(stage: AppraisalStage): string {
  if (stage.locked) return 'border-slate-200 bg-slate-50 text-slate-500'
  switch (stage.status) {
    case 'PASS':
      return 'border-emerald-200 bg-emerald-50 text-emerald-800'
    case 'FAIL':
      return 'border-red-200 bg-red-50 text-red-700'
    case 'NEEDS_SUPPLEMENT':
      return 'border-amber-200 bg-amber-50 text-amber-800'
    default:
      return 'border-slate-200 bg-slate-50 text-slate-600'
  }
}

function stageStatusText(stage: AppraisalStage): string {
  if (stage.locked) return 'Đang khóa'
  if (stage.status === 'PASS') return stage.items.length > 0 ? 'Đạt' : `Hoàn thành (${stage.done}/${stage.total})`
  return STAGE_STYLE[stage.status].label
}

/**
 * Tài liệu tổng hợp toàn bộ các trang thẩm định chỉ hiển thị khi in (print:block).
 */
export function AppraisalPrintDocument({ data }: { data: AppraisalPrintData }) {
  const totalPages = data.groups.reduce((sum, g) => sum + g.pages.length, 0)
  const unlockedCount = data.stages.filter((s) => !s.locked).length

  return (
    <article className="hidden print:block appraisal-print-doc bg-white text-slate-900">
      {/* Đầu trang tài liệu */}
      <header className="border-t-4 border-[#123A4D] pt-4 pb-4 border-b border-slate-200 mb-6 break-inside-avoid">
        <p className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-[#123A4D]">
          Hồ sơ thẩm định tín dụng
        </p>
        <h1 className="mt-1 text-[20px] font-bold tracking-tight text-slate-950 leading-snug">
          {data.workspaceTitle}
        </h1>

        <div className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-1 text-[11.5px] text-slate-600">
          <span>
            <strong className="font-semibold text-slate-800">Ngày in:</strong>{' '}
            {formatDateTime(data.printedAt)}
          </span>
          {data.printedBy && (
            <span>
              <strong className="font-semibold text-slate-800">Người in:</strong> {data.printedBy}
            </span>
          )}
          <span>
            <strong className="font-semibold text-slate-800">Phạm vi:</strong>{' '}
            {data.stages.length > 0
              ? `${unlockedCount}/${data.stages.length} giai đoạn · ${totalPages} trang`
              : `${totalPages} trang`}
          </span>
        </div>

        {/* Tóm tắt trạng thái các giai đoạn */}
        {data.stages.length > 0 && (
          <div className="mt-4 grid grid-cols-4 gap-2">
            {data.stages.map((s) => (
              <div
                key={s.stage}
                className="rounded-lg border border-slate-200 bg-slate-50/70 px-2.5 py-2"
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    Giai đoạn {s.stage}
                  </span>
                  <span
                    className={`rounded-full border px-1.5 py-0.2 text-[9.5px] font-semibold ${stageBadgeClasses(s)}`}
                  >
                    {stageStatusText(s)}
                  </span>
                </div>
                <p className="mt-1 text-[11.5px] font-semibold text-slate-800 leading-snug">
                  {s.label}
                </p>
              </div>
            ))}
          </div>
        )}
      </header>

      {/* Nội dung từng giai đoạn & từng trang */}
      <div className="space-y-7">
        {data.groups.map((group, groupIdx) => {
          const stage = group.stage
          return (
            <section key={stage ? `stage-${stage.stage}` : `group-${groupIdx}`} className="space-y-4">
              {stage && (
                <div className="flex items-center justify-between gap-3 rounded-lg bg-[#123A4D] px-4 py-2.5 text-white break-after-avoid">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-white/15 text-[11px] font-bold tabular-nums">
                      {stage.stage}
                    </span>
                    <h2 className="text-[14.5px] font-semibold tracking-tight text-white">
                      {stage.label}
                    </h2>
                  </div>
                  <span className="shrink-0 rounded-full bg-white/15 px-2.5 py-0.5 text-[11px] font-medium text-white">
                    {stageStatusText(stage)}
                  </span>
                </div>
              )}

              <div className="space-y-5">
                {group.pages.map((page) => {
                  const showPageHeading =
                    group.pages.length > 1 ||
                    !stage ||
                    page.title.trim().toLowerCase() !== stage.label.trim().toLowerCase()

                  // Lọc bỏ các đoạn trống ở cuối tài liệu
                  const nodes = [...(page.doc?.content ?? [])]
                  while (nodes.length > 0 && isEmptyParagraph(nodes[nodes.length - 1])) {
                    nodes.pop()
                  }

                  return (
                    <div key={page.page_id} className="space-y-3">
                      {showPageHeading && (
                        <h3 className="text-[13.5px] font-semibold text-[#123A4D] pb-1 border-b border-slate-200 break-after-avoid">
                          {page.title}
                        </h3>
                      )}

                      <div className="space-y-3">
                        {nodes.map((node, nodeIdx) => {
                          if (node.attrs?.hidden === true) return null
                          const key = `${page.page_id}-${String(node.attrs?.blockId ?? nodeIdx)}`

                          if (node.type === 'appraisalSection') {
                            const sectionId =
                              typeof node.attrs?.sectionId === 'string' ? node.attrs.sectionId : null
                            const section = sectionId ? page.sections[sectionId] : undefined
                            if (!section) return null
                            return <PrintSectionBlock key={key} section={section} />
                          }

                          return renderRichNode(node, key)
                        })}
                      </div>
                    </div>
                  )
                })}
              </div>
            </section>
          )
        })}
      </div>

      {/* Chân tài liệu */}
      <footer className="mt-8 pt-3 border-t border-slate-200 flex items-center justify-between text-[10.5px] text-slate-400">
        <span>{data.workspaceTitle}</span>
        <span>Xuất lúc {formatDateTime(data.printedAt)}</span>
      </footer>
    </article>
  )
}
