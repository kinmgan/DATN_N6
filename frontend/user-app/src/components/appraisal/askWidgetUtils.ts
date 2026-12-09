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
