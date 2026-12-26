import type { EnrichedCitationOut } from '@shared/index'
import katex from 'katex'
import 'katex/dist/katex.min.css'
import { Fragment, type ReactNode } from 'react'
import {
  formatCitationTooltip,
  type NumberedCitation,
} from '@/components/investigation/citationUtils'

export interface CitationRenderContext {
  byNumber: Map<number, EnrichedCitationOut>
  byId?: Map<string, NumberedCitation>
  onSelect: (citation: EnrichedCitationOut) => void
}

const UUID_PATTERN = '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'
const ID_KEY_PATTERN = '(?:record_id|chunk_id|external_query_record_id|document_chunk_id)'
const WRAPPED_RAW_CITATION_ID_RE = new RegExp(
  `[\\(\\[]\\s*(?:\`?${ID_KEY_PATTERN}\`?\\s*[:=]\\s*\`?${UUID_PATTERN}\`?\\s*[,;]*\\s*)+[\\)\\]]`,
  'gi',
)
const INLINE_RAW_CITATION_ID_RE = new RegExp(
  `[,;]?\\s*\`?${ID_KEY_PATTERN}\`?\\s*[:=]\\s*\`?(${UUID_PATTERN})\`?`,
  'gi',
)
const UUID_EXTRACT_RE = new RegExp(UUID_PATTERN, 'gi')
const LEGACY_DOC_PAGE_CITE_RE =
  /\(?\s*\[([^\[\]\n]{2,140}?)\s*(?:,|·|-|–|—|\s)\s*(?:trang|tr\.?|page|p\.?)\s*(\d+)\s*\]\s*\)?/gi
const LEGACY_PAREN_DOC_PAGE_CITE_RE =
  /\(([^()\n]{2,140}?),\s*(?:trang|tr\.?|page|p\.?)\s*(\d+)\s*\)/gi
const LEGACY_EXTERNAL_CITE_RE = /\(?\s*\[\s*(?:báo cáo\s+)?(CIC|T24)\s*\]\s*\)?/gi

function normalizeSearchText(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim()
}

function findDocumentCitationByHint(
  cites: CitationRenderContext,
  docHint: string,
  pageNumber: number,
): number | null {
  const candidates: Array<{ num: number; title: string }> = []
  for (const [num, citation] of cites.byNumber.entries()) {
    if (citation.source_type !== 'EXTERNAL_RECORD' && citation.page_number === pageNumber) {
      candidates.push({ num, title: citation.doc_title ?? '' })
    }
  }
  if (candidates.length === 0) return null
  if (candidates.length === 1) return candidates[0].num

  const hintTokens = new Set(
    normalizeSearchText(docHint)
      .split(' ')
      .filter((t) => t.length >= 2),
  )
  let bestNum = candidates[0].num
  let bestScore = -1
  for (const candidate of candidates) {
    const titleNorm = normalizeSearchText(candidate.title)
    let score = 0
    for (const token of hintTokens) {
      if (titleNorm.includes(token)) score += 1
    }
    if (score > bestScore) {
      bestScore = score
      bestNum = candidate.num
    }
  }
  return bestNum
}

function findExternalCitationByCode(
  cites: CitationRenderContext,
  systemCode: string,
): number | null {
  const target = systemCode.toUpperCase()
  for (const [num, citation] of cites.byNumber.entries()) {
    if (
      citation.source_type === 'EXTERNAL_RECORD' &&
      (citation.system_code ?? '').toUpperCase() === target
    ) {
      return num
    }
  }
  return null
}

/**
 * Chuẩn hóa các trích dẫn inline dạng cũ còn sót trong DB:
 * - `(record_id: <uuid>)` / `(chunk_id: <uuid>)`
 * - `([Tên tài liệu, Trang N])` / `[Tên tài liệu, Trang N]` / `(Tên tài liệu, Trang N)`
 * - `([CIC])` / `[T24]`
 * sang `[1]`, `[2]` để render thành chip trích dẫn inline bấm được.
 */
function normalizeInlineRawCitationIds(text: string, cites?: CitationRenderContext): string {
  if (!cites || cites.byNumber.size === 0) return text

  let normalized = text

  if (cites.byId && cites.byId.size > 0) {
    const byId = cites.byId
    normalized = normalized.replace(WRAPPED_RAW_CITATION_ID_RE, (fullMatch) => {
      const nums: number[] = []
      const matches = fullMatch.match(UUID_EXTRACT_RE) ?? []
      for (const rawUid of matches) {
        const found = byId.get(rawUid.toLowerCase())
        if (found && !nums.includes(found.number)) {
          nums.push(found.number)
        }
      }
      return nums.map((n) => `[${n}]`).join(' ')
    })

    normalized = normalized.replace(INLINE_RAW_CITATION_ID_RE, (_fullMatch, rawUid: string) => {
      const found = byId.get(rawUid.toLowerCase())
      return found ? ` [${found.number}]` : ''
    })
  }

  normalized = normalized.replace(
    LEGACY_DOC_PAGE_CITE_RE,
    (fullMatch, docHint: string, rawPage: string) => {
      const num = findDocumentCitationByHint(cites, docHint, Number(rawPage))
      return num !== null ? `[${num}]` : fullMatch
    },
  )

  normalized = normalized.replace(
    LEGACY_PAREN_DOC_PAGE_CITE_RE,
    (fullMatch, docHint: string, rawPage: string) => {
      const num = findDocumentCitationByHint(cites, docHint, Number(rawPage))
      return num !== null ? `[${num}]` : fullMatch
    },
  )

  normalized = normalized.replace(
    LEGACY_EXTERNAL_CITE_RE,
    (fullMatch, systemCode: string) => {
      const num = findExternalCitationByCode(cites, systemCode)
      return num !== null ? `[${num}]` : fullMatch
    },
  )

  if (normalized === text) return text
  return normalized.replace(/[ \t]+([.,;:!?)])/g, '$1').replace(/[ \t]{2,}/g, ' ')
}

// `$...$` chỉ là công thức khi dấu `$` bám sát nội dung, tránh bắt nhầm số tiền kiểu "$5 và $10"
const INLINE_TOKEN_RE =
  /(`[^`]+`|\$\$[^$]+\$\$|\\\(.+?\\\)|(?<![\\$\w])\$(?![\s$])[^$\n]*?[^\s\\$]\$(?![$\w])|\*\*[^*]+\*\*|\[\s*\d+(?:\s*[,;]\s*\d+)*\s*\])/g
const INLINE_CITE_RE = /^\[\s*(\d+(?:\s*[,;]\s*\d+)*)\s*\]$/
const INLINE_MATH_RE = /^(?:\$\$([^$]+)\$\$|\\\((.+)\\\)|\$([^$]+)\$)$/

// KaTeX tự escape nội dung và mặc định `trust: false` nên chèn HTML ở đây an toàn XSS
function renderMath(tex: string, displayMode: boolean, key: string | number): ReactNode {
  const html = katex.renderToString(tex.trim(), {
    displayMode,
    throwOnError: false,
    strict: 'ignore', // công thức có chữ tiếng Việt trong \text{}
  })
  return (
    <span
      key={key}
      className={displayMode ? 'block overflow-x-auto overflow-y-hidden' : undefined}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  )
}

// Khối công thức `$$...$$` hoặc `\[...\]` bắt đầu ở đầu dòng, có thể trải nhiều dòng.
// Chưa gặp dấu đóng (đang stream dở) thì trả null để hiển thị như văn bản thường.
function readMathBlock(lines: string[], start: number): { tex: string; next: number } | null {
  const first = lines[start].trim()
  const close = first.startsWith('$$') ? '$$' : first.startsWith('\\[') ? '\\]' : null
  if (!close) return null

  const body: string[] = []
  for (let i = start; i < lines.length; i += 1) {
    const line = i === start ? first.slice(2) : lines[i].trim()
    const end = line.indexOf(close)
    if (end === -1) {
      body.push(line)
      continue
    }
    // Còn chữ sau dấu đóng (ngoài dấu câu) thì để phần inline xử lý cả dòng
    if (!/^[.,;:]?$/.test(line.slice(end + 2).trim())) return null
    body.push(line.slice(0, end))
    return { tex: body.join('\n'), next: i + 1 }
  }
  return null
}

function renderCitationChip(
  num: number,
  citation: EnrichedCitationOut,
  key: string | number,
  onSelect: (citation: EnrichedCitationOut) => void,
): ReactNode {
  return (
    <button
      key={key}
      type="button"
      onClick={() => onSelect(citation)}
      title={formatCitationTooltip(citation)}
      className="mx-0.5 inline-flex h-[18px] min-w-[18px] items-center justify-center align-baseline rounded bg-slate-100 px-1 text-[11px] font-semibold tabular-nums leading-none text-slate-600 ring-1 ring-inset ring-slate-200/80 hover:bg-[#123A4D] hover:text-white hover:ring-[#123A4D] transition-colors cursor-pointer"
    >
      {num}
    </button>
  )
}

/**
 * Render inline formatting (**bold**, `code`, công thức LaTeX và chip trích dẫn [1] CIC / [2] Tài liệu · Tr.1) an toàn XSS
 */
function renderInlineMarkdown(text: string, cites?: CitationRenderContext): ReactNode[] {
  const preparedText = normalizeInlineRawCitationIds(text, cites)
  const tokens = preparedText.split(INLINE_TOKEN_RE)
  return tokens.map((token, idx) => {
    const citeMatch = token.match(INLINE_CITE_RE)
    if (citeMatch && cites) {
      const nums = Array.from(
        new Set(citeMatch[1].split(/[,;]/).map((part) => Number(part.trim()))),
      )
      if (nums.some((n) => cites.byNumber.has(n))) {
        if (nums.length === 1) {
          const citation = cites.byNumber.get(nums[0])
          if (citation) return renderCitationChip(nums[0], citation, idx, cites.onSelect)
        } else {
          return (
            <Fragment key={idx}>
              {nums.map((num, nIdx) => {
                const citation = cites.byNumber.get(num)
                return citation ? (
                  renderCitationChip(num, citation, nIdx, cites.onSelect)
                ) : (
                  <Fragment key={nIdx}>[{num}]</Fragment>
                )
              })}
            </Fragment>
          )
        }
      }
    }
    const mathMatch = token.match(INLINE_MATH_RE)
    if (mathMatch) {
      return renderMath(mathMatch[1] ?? mathMatch[2] ?? mathMatch[3], false, idx)
    }
    if (token.startsWith('**') && token.endsWith('**') && token.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-heading">
          {token.slice(2, -2)}
        </strong>
      )
    }
    if (token.startsWith('`') && token.endsWith('`') && token.length > 2) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded-md bg-surface border border-line/80 font-mono text-xs text-heading"
        >
          {token.slice(1, -1)}
        </code>
      )
    }
    return token
  })
}

function isMarkdownTableSeparator(line: string): boolean {
  const trimmed = line.trim()
  if (!trimmed.includes('|') || !trimmed.includes('-')) return false
  const cleaned = trimmed.replace(/^\|/, '').replace(/\|$/, '')
  const cells = cleaned.split('|').map((c) => c.trim())
  return cells.length > 0 && cells.every((c) => /^:?-{2,}:?$/.test(c))
}

function parseMarkdownTableCells(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '')
  return trimmed.split('|').map((cell) => cell.trim())
}

function isBlockStartLine(lines: string[], idx: number): boolean {
  const trimmed = lines[idx].trim()
  if (!trimmed) return true
  if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) return true
  if (trimmed.startsWith('>')) return true
  if (readMathBlock(lines, idx)) return true
  if (/^#{1,4}\s+/.test(trimmed)) return true
  if (/^[-*]\s+/.test(trimmed)) return true
  if (/^\d+\.\s+/.test(trimmed)) return true
  if (
    trimmed.includes('|') &&
    idx + 1 < lines.length &&
    isMarkdownTableSeparator(lines[idx + 1])
  ) {
    return true
  }
  return false
}

/**
 * Bộ parser Markdown gọn nhẹ bằng React thuần cho câu trả lời của Trợ lý AI:
 * Hỗ trợ bảng (Markdown Table), tiêu đề (`#`..`####`), trích dẫn (`>`),
 * danh sách không thứ tự (`- ` / `* `), danh sách có thứ tự (`1. `) và định dạng inline.
 */
export function renderMarkdownContent(content: string, cites?: CitationRenderContext): ReactNode {
  const lines = content.split(/\r?\n/)
  const blocks: ReactNode[] = []

  let i = 0
  while (i < lines.length) {
    const rawLine = lines[i]
    const trimmed = rawLine.trim()

    if (!trimmed) {
      i += 1
      continue
    }

    // 0. Khối công thức LaTeX
    const mathBlock = readMathBlock(lines, i)
    if (mathBlock) {
      blocks.push(renderMath(mathBlock.tex, true, `math-${i}`))
      i = mathBlock.next
      continue
    }

    // 0b. Đường kẻ ngang (`---`, `***`, `___`)
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      blocks.push(<hr key={`hr-${i}`} className="my-3 border-line" />)
      i += 1
      continue
    }

    // 1. Markdown Table (`| Col 1 | Col 2 |` kèm dòng phân cách `| --- | --- |`)
    if (
      trimmed.includes('|') &&
      i + 1 < lines.length &&
      isMarkdownTableSeparator(lines[i + 1])
    ) {
      const headers = parseMarkdownTableCells(lines[i])
      i += 2
      const rows: string[][] = []
      while (
        i < lines.length &&
        lines[i].trim() !== '' &&
        lines[i].trim().includes('|')
      ) {
        if (!isMarkdownTableSeparator(lines[i])) {
          rows.push(parseMarkdownTableCells(lines[i]))
        }
        i += 1
      }

      blocks.push(
        <div
          key={`table-${i}`}
          className="overflow-x-auto my-2 rounded-xl border border-line bg-surface/40"
        >
          <table className="w-full text-xs sm:text-sm border-collapse">
            <thead>
              <tr className="bg-platinum/60 border-b border-line text-left">
                {headers.map((header, hIdx) => (
                  <th
                    key={hIdx}
                    className="px-3 py-2 font-semibold text-heading whitespace-nowrap"
                  >
                    {renderInlineMarkdown(header, cites)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line/60">
              {rows.map((row, rIdx) => (
                <tr
                  key={rIdx}
                  className="hover:bg-surface/80 transition-colors"
                >
                  {headers.map((_, cIdx) => (
                    <td
                      key={cIdx}
                      className="px-3 py-2 text-body align-top leading-relaxed"
                    >
                      {renderInlineMarkdown(row[cIdx] ?? '', cites)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      )
      continue
    }

    // 2. Markdown Headings (`#`, `##`, `###`, `####`)
    const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/)
    if (headingMatch) {
      const level = headingMatch[1].length
      const headingText = headingMatch[2]
      const headingClass =
        level <= 2
          ? 'text-base sm:text-[17px] font-semibold text-heading pt-2 tracking-tight'
          : 'text-[15px] font-semibold text-heading pt-1'
      blocks.push(
        <div key={`heading-${i}`} className={headingClass}>
          {renderInlineMarkdown(headingText, cites)}
        </div>,
      )
      i += 1
      continue
    }

    // 3. Blockquote (`> ...`)
    if (trimmed.startsWith('>')) {
      const quoteLines: string[] = []
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ''))
        i += 1
      }
      blocks.push(
        <blockquote
          key={`quote-${i}`}
          className="border-l-2 border-slate-300 bg-slate-50/80 px-3.5 py-2 rounded-r-lg text-slate-700 italic space-y-1"
        >
          {quoteLines.map((qLine, qIdx) => (
            <p key={qIdx} className="leading-relaxed">
              {renderInlineMarkdown(qLine, cites)}
            </p>
          ))}
        </blockquote>,
      )
      continue
    }

    // 4. Unordered list (`- ...` hoặc `* ...`)
    if (/^[-*]\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''))
        i += 1
      }
      blocks.push(
        <ul key={`ulist-${i}`} className="list-disc pl-5 space-y-1.5 text-slate-800">
          {items.map((item, itemIdx) => (
            <li key={itemIdx} className="leading-7">
              {renderInlineMarkdown(item, cites)}
            </li>
          ))}
        </ul>,
      )
      continue
    }

    // 5. Ordered list (`1. ...`, `2. ...`)
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''))
        i += 1
      }
      blocks.push(
        <ol key={`olist-${i}`} className="list-decimal pl-5 space-y-1.5 text-slate-800">
          {items.map((item, itemIdx) => (
            <li key={itemIdx} className="leading-7">
              {renderInlineMarkdown(item, cites)}
            </li>
          ))}
        </ol>,
      )
      continue
    }

    // 6. Đoạn văn bản thường
    const paragraphLines: string[] = [lines[i]]
    i += 1
    while (i < lines.length && !isBlockStartLine(lines, i)) {
      paragraphLines.push(lines[i])
      i += 1
    }

    blocks.push(
      <p key={`p-${i}`} className="leading-7 text-slate-800">
        {paragraphLines.map((line, lIdx) => (
          <span key={lIdx}>
            {lIdx > 0 && <br />}
            {renderInlineMarkdown(line, cites)}
          </span>
        ))}
      </p>,
    )
  }

  return <div className="space-y-3.5 text-[15px] leading-7">{blocks}</div>
}
