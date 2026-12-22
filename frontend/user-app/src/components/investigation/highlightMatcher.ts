import type { OcrBlockOut, OcrPageOut, OcrTableCellOut } from '@shared/index'

/** Khung chuẩn hóa [x0, y0, x1, y1] theo tỉ lệ 0..1 của kích thước trang */
export type NormalizedRect = [number, number, number, number]

export interface RawHighlightBox {
  page: number | null
  x0: number
  y0: number
  x1: number
  y1: number
  pageWidth: number | null
  pageHeight: number | null
}

const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v))

function normalizeText(raw: string): string {
  return raw
    .toLowerCase()
    .replace(/[|•·▪▫—–]/g, ' ')
    .replace(/[^\p{L}\p{N}.,/%()-]+/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function stripDiacritics(text: string): string {
  return text
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
}

function tokenize(asciiText: string): string[] {
  return asciiText
    .split(/\s+/)
    .map((t) => t.replace(/^[.,;:()%-]+|[.,;:()%-]+$/g, ''))
    .filter((t) => t.length >= 2 || /^\d+$/.test(t))
}

function isLongNumericToken(token: string): boolean {
  const digits = token.replace(/[^\d]/g, '')
  return digits.length >= 4
}

function unionRects(rects: NormalizedRect[]): NormalizedRect | null {
  if (rects.length === 0) return null
  let x0 = 1
  let y0 = 1
  let x1 = 0
  let y1 = 0
  for (const r of rects) {
    if (r[0] < x0) x0 = r[0]
    if (r[1] < y0) y0 = r[1]
    if (r[2] > x1) x1 = r[2]
    if (r[3] > y1) y1 = r[3]
  }
  return [clamp(x0, 0, 1), clamp(y0, 0, 1), clamp(x1, 0, 1), clamp(y1, 0, 1)]
}

function cellToNormRect(cell: OcrTableCellOut): NormalizedRect | null {
  const b = cell.bbox
  if (!b || !b.page_width || !b.page_height) return null
  return [
    clamp(b.x0 / b.page_width, 0, 1),
    clamp(b.y0 / b.page_height, 0, 1),
    clamp(b.x1 / b.page_width, 0, 1),
    clamp(b.y1 / b.page_height, 0, 1),
  ]
}

function rectsOverlap(a: NormalizedRect, b: NormalizedRect): boolean {
  const pad = 0.01
  return a[0] <= b[2] + pad && a[2] >= b[0] - pad && a[1] <= b[3] + pad && a[3] >= b[1] - pad
}

function scoreCandidate(
  candidateRaw: string,
  asciiQuote: string,
  quoteTokens: string[],
  quoteLongNums: string[],
): number {
  const asciiCand = stripDiacritics(normalizeText(candidateRaw))
  if (!asciiCand) return 0

  // Khớp nguyên cụm: ưu tiên ứng viên gọn sát với quote nhất
  if (asciiCand.includes(asciiQuote)) {
    const tightness = asciiQuote.length / Math.max(asciiCand.length, 1)
    return 1.0 + tightness * 0.5
  }

  // Trường hợp quote dài hơn ứng viên một chút nhưng ứng viên nằm trọn trong quote
  if (asciiQuote.includes(asciiCand) && asciiCand.length >= Math.min(20, asciiQuote.length * 0.6)) {
    const coverage = asciiCand.length / Math.max(asciiQuote.length, 1)
    return 0.75 + coverage * 0.35
  }

  const candTokenSet = new Set(tokenize(asciiCand))
  if (candTokenSet.size === 0) return 0

  let matched = 0
  for (const tok of quoteTokens) {
    if (candTokenSet.has(tok)) matched += 1
  }
  if (matched === 0) return 0

  const recall = matched / quoteTokens.length
  const precision = matched / candTokenSet.size
  const f1 = (2 * recall * precision) / (recall + precision)

  let score = 0.65 * recall + 0.35 * f1

  // Các con số tài chính dài (vd: 393.088.335.567) có tính phân biệt rất cao
  if (quoteLongNums.length > 0) {
    const numMatched = quoteLongNums.filter((n) => candTokenSet.has(n)).length
    const numRatio = numMatched / quoteLongNums.length
    score = score * (0.7 + 0.3 * numRatio) + numRatio * 0.15
  }

  return score
}

interface CandidateMatch {
  rect: NormalizedRect
  baseScore: number
  totalScore: number
}

function matchTableBlock(
  block: OcrBlockOut,
  asciiQuote: string,
  quoteTokens: string[],
  quoteLongNums: string[],
  overlapBonus: number,
): CandidateMatch | null {
  const cells = block.table?.cells
  if (!cells || cells.length === 0) return null

  const byRow = new Map<number, OcrTableCellOut[]>()
  for (const cell of cells) {
    const list = byRow.get(cell.row)
    if (list) list.push(cell)
    else byRow.set(cell.row, [cell])
  }

  const rows = Array.from(byRow.entries())
    .sort((a, b) => a[0] - b[0])
    .map(([, rowCells]) => {
      const sorted = [...rowCells].sort((a, b) => a.col - b.col)
      const text = sorted
        .map((c) => c.text.trim())
        .filter(Boolean)
        .join(' ')
      const rects = sorted.map(cellToNormRect).filter((r): r is NormalizedRect => r !== null)
      return { text, rect: unionRects(rects) }
    })
    .filter((r) => r.text.length > 0 && r.rect !== null)

  if (rows.length === 0) return null

  let best: CandidateMatch | null = null
  const maxWindow = Math.min(4, rows.length)

  for (let start = 0; start < rows.length; start += 1) {
    for (let win = 1; win <= maxWindow && start + win <= rows.length; win += 1) {
      const slice = rows.slice(start, start + win)
      const text = slice.map((r) => r.text).join(' ')
      const baseScore = scoreCandidate(text, asciiQuote, quoteTokens, quoteLongNums)
      if (baseScore < 0.55) continue
      const rect = unionRects(slice.map((r) => r.rect!))
      if (!rect) continue
      const totalScore = baseScore + overlapBonus - (win - 1) * 0.025
      if (!best || totalScore > best.totalScore) {
        best = { rect, baseScore, totalScore }
      }
    }
  }

  return best
}

function matchTextBlock(
  block: OcrBlockOut,
  asciiQuote: string,
  quoteTokens: string[],
  quoteLongNums: string[],
  overlapBonus: number,
): CandidateMatch | null {
  const box = block.bbox_norm
  if (!box) return null
  const [bx0, by0, bx1, by1] = box
  const lines = block.text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean)

  if (lines.length === 0) return null

  let best: CandidateMatch | null = null

  if (lines.length >= 2) {
    const maxWindow = Math.min(6, lines.length)
    const lineH = (by1 - by0) / lines.length
    const padY = lineH * 0.18

    for (let start = 0; start < lines.length; start += 1) {
      for (let win = 1; win <= maxWindow && start + win <= lines.length; win += 1) {
        const text = lines.slice(start, start + win).join(' ')
        const baseScore = scoreCandidate(text, asciiQuote, quoteTokens, quoteLongNums)
        if (baseScore < 0.55) continue

        const y0 = clamp(by0 + start * lineH - padY, by0, by1)
        const y1 = clamp(by0 + (start + win) * lineH + padY, by0, by1)
        const rect: NormalizedRect = [bx0, y0, bx1, y1]
        const totalScore = baseScore + overlapBonus - (win - 1) * 0.025
        if (!best || totalScore > best.totalScore) {
          best = { rect, baseScore, totalScore }
        }
      }
    }
  }

  // Fallback mức nguyên block (ví dụ đoạn 1 dòng hoặc quote trải rộng nhiều dòng)
  const blockScore = scoreCandidate(block.text, asciiQuote, quoteTokens, quoteLongNums)
  if (blockScore >= 0.55) {
    const totalScore = blockScore + overlapBonus - (lines.length >= 2 ? 0.08 : 0)
    if (!best || totalScore > best.totalScore) {
      best = { rect: box, baseScore: blockScore, totalScore }
    }
  }

  return best
}

export function normalizeFallbackBoxes(
  boxes: RawHighlightBox[],
  fallbackPageSize: { width: number; height: number } | null,
): NormalizedRect[] {
  const out: NormalizedRect[] = []
  for (const box of boxes) {
    const pw = box.pageWidth || fallbackPageSize?.width || 0
    const ph = box.pageHeight || fallbackPageSize?.height || 0
    if (!pw || !ph) continue
    out.push([
      clamp(box.x0 / pw, 0, 1),
      clamp(box.y0 / ph, 0, 1),
      clamp(box.x1 / pw, 0, 1),
      clamp(box.y1 / ph, 0, 1),
    ])
  }
  return out
}

/**
 * Thu hẹp bounding box highlight từ mức chunk (cả bảng / nhiều đoạn) xuống đúng hàng/dòng khớp `quoteSnippet`
 * dựa trên dữ liệu `ocrPage` của trang hiện tại. Tự động fallback về `fallbackBoxes` nếu chưa có OCR hoặc không khớp.
 */
export function resolveCitationHighlightBoxes(
  ocrPage: OcrPageOut | null,
  fallbackBoxes: RawHighlightBox[],
  quoteSnippet: string | null | undefined,
  fallbackPageSize: { width: number; height: number } | null,
): NormalizedRect[] {
  const fallbackRects = normalizeFallbackBoxes(fallbackBoxes, fallbackPageSize)
  if (!ocrPage || ocrPage.blocks.length === 0 || !quoteSnippet?.trim()) {
    return fallbackRects
  }

  const asciiQuote = stripDiacritics(normalizeText(quoteSnippet))
  const quoteTokens = tokenize(asciiQuote)
  if (quoteTokens.length === 0) {
    return fallbackRects
  }
  const quoteLongNums = quoteTokens.filter(isLongNumericToken)

  let best: CandidateMatch | null = null

  for (const block of ocrPage.blocks) {
    const overlapsFallback =
      fallbackRects.length > 0 &&
      block.bbox_norm !== null &&
      fallbackRects.some((fb) => rectsOverlap(block.bbox_norm!, fb))
    const overlapBonus = overlapsFallback ? 0.12 : 0

    const tableMatch = matchTableBlock(block, asciiQuote, quoteTokens, quoteLongNums, overlapBonus)
    if (tableMatch && (!best || tableMatch.totalScore > best.totalScore)) {
      best = tableMatch
    }

    const textMatch = matchTextBlock(block, asciiQuote, quoteTokens, quoteLongNums, overlapBonus)
    if (textMatch && (!best || textMatch.totalScore > best.totalScore)) {
      best = textMatch
    }
  }

  if (best && best.baseScore >= 0.55) {
    return [best.rect]
  }
  return fallbackRects
}
