import type { TurnOut } from '@shared/index'
import { buildNumberedCitations, getInlineCitationParts } from '@/components/investigation/citationUtils'

export const MAX_QUOTE_LENGTH = 1000
const TITLE_SNIPPET_LENGTH = 50

function truncate(text: string, max: number): string {
  return text.length > max ? `${text.slice(0, max).trimEnd()}…` : text
}

export function buildAskThreadTitle(selectedText: string): string {
  const snippet = truncate(selectedText.replace(/\s+/g, ' ').trim(), TITLE_SNIPPET_LENGTH)
  return `Hỏi từ trang thẩm định: ${snippet}`
}

/** Ghép đoạn bôi đen vào câu hỏi theo mẫu của kế hoạch (đoạn trích cắt tối đa 1000 ký tự) */
export function buildAskQuery(sectionTitle: string, selectedText: string, question: string): string {
  const quote = truncate(selectedText.trim(), MAX_QUOTE_LENGTH)
  const header = sectionTitle
    ? `Về đoạn sau trong mục "${sectionTitle}" của trang thẩm định:`
    : 'Về đoạn sau trong trang thẩm định:'
  return `${header}\n"${quote}"\n\nCâu hỏi: ${question}`
}

/**
 * Các đoạn văn để chèn câu trả lời vào tờ trình (khối người dùng ngay sau khối AI).
 * Giữ số [n] trong câu trả lời và thêm một đoạn "Nguồn" ứng với các số đó, vì khối người dùng không có chip trích dẫn.
 */
export function buildReportInsertion(turn: TurnOut): string[] {
  const answer = (turn.final_answer ?? '').replace(/\*\*/g, '').trim()
  if (!answer) return []
  const paragraphs = answer.split(/\n\s*\n/).flatMap((block) => {
    const lines = block.split('\n').map((l) => l.trim()).filter(Boolean)
    // Danh sách gạch đầu dòng: mỗi ý một đoạn; còn lại nối các dòng thành một đoạn
    return lines.some((l) => /^([-*•]|\d+[.)])\s/.test(l)) ? lines : lines.length > 0 ? [lines.join(' ')] : []
  })
  const used = new Set(Array.from(answer.matchAll(/\[(\d+)\]/g), (m) => Number(m[1])))
  const sources = buildNumberedCitations(turn.evidences)
    .filter((n) => used.has(n.number))
    .map((n) => {
      const { title, pageSuffix } = getInlineCitationParts(n.citation)
      return `[${n.number}] ${title}${pageSuffix ? ` · ${pageSuffix}` : ''}`
    })
  if (sources.length > 0) paragraphs.push(`Nguồn: ${sources.join('; ')}.`)
  return paragraphs
}
