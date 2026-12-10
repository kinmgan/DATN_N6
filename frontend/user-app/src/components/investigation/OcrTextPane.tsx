import { useState } from 'react'
import { AlertTriangle, Check, Copy, RotateCw } from 'lucide-react'
import type {
  OcrBlockOut,
  OcrPageOut,
  OcrReviewReason,
  OcrSummaryOut,
  OcrTableCellOut,
  WorkspaceDocumentOcrPageResponse,
} from '@shared/index'
import { OcrTable } from './OcrTable'

/** Vùng cần tô trên ảnh trang: `box` = [x0, y0, x1, y1] chuẩn hóa 0..1 */
export interface OcrHighlight {
  blockId: string
  box: [number, number, number, number]
}

const REASON_LABELS: Record<OcrReviewReason, string> = {
  LOW_CONFIDENCE: 'Độ tin cậy thấp',
  MANY_DROPPED_LINES: 'Nhiều dòng quá mờ đã bị bỏ qua',
  PAGE_SKIPPED: 'Không đọc được nội dung trang',
  OCR_WARNING: 'Có cảnh báo khi đọc trang',
}

const DISCLAIMER = 'Độ tin cậy do mô hình OCR tự đánh giá, không bảo đảm nội dung đúng.'

const percent = (value: number) => `${Math.round(value * 100)}%`

function pageLabel(page: number, summary: OcrSummaryOut | null): string {
  const notes = [
    summary?.review_pages.includes(page) ? 'cần kiểm tra' : null,
    summary?.rotated_pages.includes(page) ? 'đã tự xoay' : null,
  ].filter(Boolean)
  return notes.length ? `Trang ${page} — ${notes.join(', ')}` : `Trang ${page}`
}

function QualityLabel({ page }: { page: OcrPageOut }) {
  if (page.needs_review === null) {
    return <span className="text-muted">Chưa có dữ liệu chất lượng</span>
  }
  const reasons = (page.review_reasons ?? []).map((r) => REASON_LABELS[r]).join('; ')
  const source =
    page.extraction === 'text_layer'
      ? 'Text gốc'
      : page.extraction === 'word' || page.extraction === 'plain'
        ? 'Văn bản số'
        : page.confidence !== null
          ? `Tin cậy ${percent(page.confidence)}`
          : null
  return (
    <>
      {source && (
        <span title={page.confidence !== null ? DISCLAIMER : undefined} className="font-medium text-heading">
          {source}
        </span>
      )}
      {page.needs_review && (
        <span
          title={page.warnings.join('\n') || undefined}
          className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-amber-700"
        >
          <AlertTriangle className="h-3 w-3 shrink-0" />
          {reasons || 'Cần kiểm tra'}
        </span>
      )}
    </>
  )
}

interface OcrPageStatusBarProps {
  page: OcrPageOut | null
  summary: OcrSummaryOut | null
  currentPage: number
  totalPages: number
  onSelectPage: (page: number) => void
}

export function OcrPageStatusBar({
  page,
  summary,
  currentPage,
  totalPages,
  onSelectPage,
}: OcrPageStatusBarProps) {
  return (
    <div className="flex flex-wrap items-center gap-2 border-t border-line/60 px-2.5 py-1.5 text-[11px]">
      {totalPages > 0 && (
        <select
          value={currentPage}
          onChange={(e) => onSelectPage(Number(e.target.value))}
          aria-label="Chọn trang"
          className="rounded-md border border-line bg-surface px-1.5 py-1 text-[11px] text-body outline-none focus:border-brand"
        >
          {Array.from({ length: totalPages }, (_, i) => (
            <option key={i + 1} value={i + 1}>
              {pageLabel(i + 1, summary)}
            </option>
          ))}
        </select>
      )}
      {page && Boolean(page.rotation_applied) && (
        <span className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-blue-700">
          <RotateCw className="h-3 w-3 shrink-0" />
          Đã tự xoay {page.rotation_applied}°
        </span>
      )}
      {page && <QualityLabel page={page} />}
    </div>
  )
}

interface OcrTextPaneProps {
  response: WorkspaceDocumentOcrPageResponse | null
  error: string | null
  activeBlockId: string | null
  onHover: (highlight: OcrHighlight | null) => void
  onSelect: (highlight: OcrHighlight) => void
}

function blockHighlight(block: OcrBlockOut): OcrHighlight | null {
  return block.bbox_norm ? { blockId: block.block_id, box: block.bbox_norm } : null
}

function cellHighlight(block: OcrBlockOut, cell: OcrTableCellOut): OcrHighlight | null {
  const b = cell.bbox
  if (!b?.page_width || !b.page_height) return blockHighlight(block)
  return {
    blockId: block.block_id,
    box: [b.x0 / b.page_width, b.y0 / b.page_height, b.x1 / b.page_width, b.y1 / b.page_height],
  }
}

export function OcrTextPane({ response, error, activeBlockId, onHover, onSelect }: OcrTextPaneProps) {
  const [copied, setCopied] = useState<string | null>(null)

  if (error) {
    return (
      <p role="alert" className="m-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
        {error}
      </p>
    )
  }
  if (!response) return <p className="py-10 text-center text-sm text-muted">Đang tải văn bản…</p>
  const { page } = response
  if (!response.available || !page) {
    return <p className="px-4 py-10 text-center text-sm text-muted">Chưa có kết quả trích xuất chi tiết.</p>
  }

  const blocks = [...page.blocks].sort((a, b) => a.paragraph_index - b.paragraph_index)
  const pageText = blocks.map((b) => b.text).join('\n\n')
  const select = (highlight: OcrHighlight | null) => {
    if (highlight) onSelect(highlight)
  }

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(pageText)
      setCopied(pageText)
    } catch {
      setCopied(null) // trình duyệt chặn clipboard: người dùng vẫn bôi đen chép tay được
    }
  }

  return (
    <div className="space-y-2 p-3">
      <div className="flex items-center justify-between">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">Văn bản trích xuất</p>
        {blocks.length > 0 && (
          <button
            type="button"
            onClick={() => void copy()}
            className="inline-flex items-center gap-1 rounded px-1.5 py-1 text-[11px] text-muted hover:bg-surface hover:text-heading"
          >
            {copied === pageText ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
            {copied === pageText ? 'Đã sao chép' : 'Sao chép trang'}
          </button>
        )}
      </div>
      {blocks.length === 0 && <p className="py-6 text-center text-sm text-muted">Trang không có văn bản.</p>}
      {blocks.map((block) => {
        const lowConfidence =
          block.confidence !== null && block.confidence < response.review_confidence_threshold
        return (
          <div
            key={block.block_id}
            data-block-id={block.block_id}
            title={lowConfidence ? `Độ tin cậy ${percent(block.confidence ?? 0)}` : undefined}
            onMouseEnter={() => onHover(blockHighlight(block))}
            onMouseLeave={() => onHover(null)}
            onClick={() => select(blockHighlight(block))}
            className={`cursor-pointer rounded-md border p-2 select-text ${
              activeBlockId === block.block_id ? 'border-amber-500' : 'border-transparent hover:border-line'
            } ${lowConfidence ? 'bg-amber-50' : ''}`}
          >
            {block.table ? (
              <OcrTable
                table={block.table}
                onHoverCell={(cell) => onHover(cell ? cellHighlight(block, cell) : null)}
                onSelectCell={(cell) => select(cellHighlight(block, cell))}
              />
            ) : (
              <p className="whitespace-pre-wrap text-xs leading-relaxed text-body">{block.text}</p>
            )}
          </div>
        )
      })}
    </div>
  )
}
