import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Columns2,
  ExternalLink,
  Minus,
  Plus,
  RotateCw,
  X,
} from 'lucide-react'
import type { OcrSummaryOut, WorkspaceDocumentOcrPageResponse } from '@shared/index'
import { renderMarkdownContent } from '@/components/conversation/markdownRenderer'
import { getErrorMessage } from '@/lib/api-client'
import { workspaceService } from '@/services/workspace.service'
import { resolveCitationHighlightBoxes, type RawHighlightBox } from './highlightMatcher'
import { OcrTextPane, type OcrHighlight } from './OcrTextPane'

function formatOcrPageOptionLabel(page: number, summary: OcrSummaryOut | null): string {
  const notes = [
    summary?.review_pages.includes(page) ? 'cần kiểm tra' : null,
    summary?.rotated_pages.includes(page) ? 'đã tự xoay' : null,
  ].filter(Boolean)
  return notes.length ? `Trang ${page} — ${notes.join(', ')}` : `Trang ${page}`
}

export interface PhysicalDocumentViewerProps {
  workspaceId: string
  contentId: string
  docTitle?: string | null
  documentType?: string | null
  sourceScope?: 'WORKSPACE' | 'KNOWLEDGE' | null
  initialPageNumber?: number | null
  highlightChunkId?: string | null
  highlightBoxes?: Array<Record<string, unknown>> | null
  quoteSnippet?: string | null
  /** Xem song song ảnh gốc và văn bản trích xuất; panel cha giữ trạng thái để mở rộng độ ngang */
  sideBySide: boolean
  onSideBySideChange: (value: boolean) => void
  onBackToSearch?: () => void
  onClose: () => void
}

interface PageImage {
  page: number
  objectUrl: string
  pageWidth: number
  pageHeight: number
  totalPages: number
}

interface TextDocumentView {
  text: string
  mimeType: string
  isMarkdown: boolean
}

const ZOOM_STEPS = [75, 100, 125, 150, 200]

function normalizeForQuoteMatch(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[đĐ]/g, 'd')
    .replace(/[*`_~#]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase()
}

function extractQuoteCandidates(quoteSnippet: string): string[] {
  const full = normalizeForQuoteMatch(quoteSnippet.replace(/\|/g, ' '))
  const parts = quoteSnippet
    .split(/[\n|]+/)
    .map((part) => normalizeForQuoteMatch(part))
    .filter((part) => part.length >= 6)
    .sort((a, b) => b.length - a.length)

  const unique: string[] = []
  for (const item of [full, ...parts]) {
    if (item.length >= 4 && !unique.includes(item)) {
      unique.push(item)
    }
  }
  return unique
}

function looksLikeMarkdown(mimeType: string, text: string, title?: string | null): boolean {
  if (mimeType === 'text/markdown' || mimeType === 'text/x-markdown') return true
  if ((title ?? '').toLowerCase().endsWith('.md')) return true
  return /(^|\n)\s*(#{1,4}\s|\|.+\|\s*\r?\n\s*\|[-:| ]+\|)/m.test(text)
}

function looksLikeTextTitle(title?: string | null): boolean {
  const lower = (title ?? '').trim().toLowerCase()
  return (
    lower.endsWith('.md') ||
    lower.endsWith('.txt') ||
    lower.endsWith('.csv') ||
    lower.endsWith('.json')
  )
}

function toNumber(value: unknown): number | null {
  const n = typeof value === 'string' ? Number(value) : value
  return typeof n === 'number' && Number.isFinite(n) ? n : null
}

function normalizeBoxes(raw: Array<Record<string, unknown>> | null | undefined): RawHighlightBox[] {
  if (!raw) return []
  const result: RawHighlightBox[] = []
  for (const item of raw) {
    const x0 = toNumber(item.x0)
    const y0 = toNumber(item.y0)
    const x1 = toNumber(item.x1)
    const y1 = toNumber(item.y1)
    if (x0 === null || y0 === null || x1 === null || y1 === null) continue
    result.push({
      page: toNumber(item.page),
      x0,
      y0,
      x1,
      y1,
      pageWidth: toNumber(item.page_width),
      pageHeight: toNumber(item.page_height),
    })
  }
  return result
}

const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v))

const A4_RATIO = 595 / 842

/** Vị trí theo % của khung [x0, y0, x1, y1] đã chuẩn hóa 0..1 */
function boxStyle([x0, y0, x1, y1]: [number, number, number, number]) {
  return {
    left: `${x0 * 100}%`,
    top: `${y0 * 100}%`,
    width: `${(x1 - x0) * 100}%`,
    height: `${(y1 - y0) * 100}%`,
  }
}

export function PhysicalDocumentViewer({
  workspaceId,
  contentId,
  docTitle,
  documentType,
  sourceScope,
  initialPageNumber,
  highlightBoxes,
  quoteSnippet,
  sideBySide,
  onSideBySideChange,
  onBackToSearch,
  onClose,
}: PhysicalDocumentViewerProps) {
  const startPage = initialPageNumber && initialPageNumber > 0 ? initialPageNumber : 1
  const [currentPage, setCurrentPage] = useState(startPage)
  const [prevStartPage, setPrevStartPage] = useState(startPage)
  if (startPage !== prevStartPage) {
    setPrevStartPage(startPage)
    setCurrentPage(startPage)
  }
  const [zoom, setZoom] = useState(100)
  const [pageImage, setPageImage] = useState<PageImage | null>(null)
  const [textDocument, setTextDocument] = useState<TextDocumentView | null>(null)
  const [forceImageFallback, setForceImageFallback] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [quoteOpen, setQuoteOpen] = useState(true)
  const firstHighlightRef = useRef<HTMLDivElement | null>(null)
  const textPaneRef = useRef<HTMLDivElement | null>(null)
  const markdownContainerRef = useRef<HTMLDivElement | null>(null)
  // Kết quả gắn kèm số trang: đổi trang là bỏ qua dữ liệu cũ, không cần reset trong effect
  const [ocr, setOcr] = useState<{
    page: number
    response: WorkspaceDocumentOcrPageResponse | null
    error: string | null
  } | null>(null)
  const [mediaKind, setMediaKind] = useState<WorkspaceDocumentOcrPageResponse['media_kind'] | null>(null)
  const [hovered, setHovered] = useState<{ page: number; highlight: OcrHighlight } | null>(null)
  const [selected, setSelected] = useState<{ page: number; highlight: OcrHighlight } | null>(null)
  const [viewRotation, setViewRotation] = useState<{ page: number; degrees: number } | null>(null)

  // Lưu ý: parent đặt `key={contentId}` nên chuyển trích dẫn trong cùng tài liệu không remount lại ảnh trang
  // Nếu tài liệu thuộc loại `other` (ví dụ Markdown / văn bản thuần), ưu tiên đọc text gốc để render chuẩn UTF-8
  useEffect(() => {
    if (mediaKind !== 'other') return
    let cancelled = false
    workspaceService
      .fetchRawDocumentText(workspaceId, contentId)
      .then((res) => {
        if (cancelled) return
        if (res.isText && res.text !== null) {
          setError(null)
          setTextDocument({
            text: res.text,
            mimeType: res.mimeType,
            isMarkdown: looksLikeMarkdown(res.mimeType, res.text, docTitle),
          })
        } else {
          setForceImageFallback(true)
        }
      })
      .catch(() => {
        if (!cancelled) setForceImageFallback(true)
      })
    return () => {
      cancelled = true
    }
  }, [workspaceId, contentId, mediaKind, docTitle])

  // Tải ảnh trang song song ngay lập tức (không chờ /ocr trả về mediaKind trước) trừ khi nhận diện là file text
  const shouldFetchPageImage =
    mediaKind === 'pdf' ||
    mediaKind === 'image' ||
    (mediaKind === null && !looksLikeTextTitle(docTitle)) ||
    (mediaKind === 'other' && forceImageFallback)
  useEffect(() => {
    if (!shouldFetchPageImage) return
    let cancelled = false
    let createdUrl: string | null = null
    workspaceService
      .fetchRenderedPageBlob(workspaceId, contentId, currentPage)
      .then((img) => {
        if (cancelled) {
          URL.revokeObjectURL(img.objectUrl)
          return
        }
        createdUrl = img.objectUrl
        setError(null)
        setPageImage({ ...img, page: currentPage })
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setPageImage(null)
          setError(getErrorMessage(err, 'Không tải được trang tài liệu gốc'))
        }
      })
    return () => {
      cancelled = true
      if (createdUrl) URL.revokeObjectURL(createdUrl)
    }
  }, [workspaceId, contentId, currentPage, shouldFetchPageImage])

  // Lần đầu gọi để biết loại tệp (có hiện nút xem song song không, hoặc tải thẳng Markdown/text),
  // khi xem song song, hoặc trên trang có trích dẫn nguyên văn để thu hẹp khung highlight về đúng hàng/dòng
  const hasQuoteOnCurrentPage = Boolean(quoteSnippet?.trim()) && currentPage === startPage
  const needOcr = sideBySide || mediaKind === null || (hasQuoteOnCurrentPage && !textDocument)
  useEffect(() => {
    if (!needOcr) return
    let cancelled = false
    workspaceService
      .getDocumentOcrPage(workspaceId, contentId, currentPage)
      .then((response) => {
        if (cancelled) return
        setOcr({ page: currentPage, response, error: null })
        setMediaKind(response.media_kind)
        if (response.media_kind === 'other') onSideBySideChange(false)
      })
      .catch((err: unknown) => {
        if (cancelled) return
        const message = getErrorMessage(err, 'Không tải được văn bản trích xuất')
        setOcr({ page: currentPage, response: null, error: message })
        setMediaKind((prev) => prev ?? 'pdf')
      })
    return () => {
      cancelled = true
    }
  }, [workspaceId, contentId, currentPage, needOcr, onSideBySideChange])

  // Tự động tô sáng và cuộn tới đoạn khớp `quoteSnippet` khi hiển thị Markdown/văn bản gốc
  useEffect(() => {
    const container = markdownContainerRef.current
    if (!container || !textDocument || !quoteSnippet?.trim()) return

    const HIGHLIGHT_CLASSES = ['bg-amber-100/90', 'ring-2', 'ring-amber-400', 'rounded-md']
    const prevMarked = container.querySelectorAll('[data-quote-match="true"]')
    prevMarked.forEach((el) => {
      el.removeAttribute('data-quote-match')
      el.classList.remove(...HIGHLIGHT_CLASSES)
    })

    const candidates = extractQuoteCandidates(quoteSnippet)
    if (candidates.length === 0) return

    const blocks = Array.from(container.querySelectorAll<HTMLElement>('tr, li, p, blockquote, div'))
    let bestEl: HTMLElement | null = null
    let bestScore = 0

    for (const el of blocks) {
      if (el.tagName === 'DIV' && el.querySelector('p, li, tr, table, blockquote')) continue
      const normText = normalizeForQuoteMatch(el.textContent ?? '')
      if (normText.length < 4) continue

      let score = 0
      for (let i = 0; i < candidates.length; i += 1) {
        const cand = candidates[i]
        if (normText.includes(cand)) {
          score += cand.length * (i === 0 ? 3 : 2)
        }
      }
      if (score > bestScore) {
        bestScore = score
        bestEl = el
      }
    }

    if (bestEl) {
      bestEl.setAttribute('data-quote-match', 'true')
      bestEl.classList.add(...HIGHLIGHT_CLASSES)
      bestEl.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }, [textDocument, quoteSnippet])

  const renderedMarkdown = useMemo(
    () => (textDocument?.isMarkdown ? renderMarkdownContent(textDocument.text) : null),
    [textDocument],
  )

  const totalPages = pageImage?.totalPages || 0
  const activePageImage = pageImage?.page === currentPage ? pageImage : null
  const isPageLoading = !textDocument && !error && !activePageImage
  const canCompare = mediaKind === 'pdf' || mediaKind === 'image'
  const comparing = sideBySide && mediaKind !== 'other'
  const ocrForPage = ocr?.page === currentPage ? ocr : null
  const ocrPage = ocrForPage?.response?.page ?? null
  const activeOcr =
    (hovered?.page === currentPage ? hovered.highlight : null) ??
    (selected?.page === currentPage ? selected.highlight : null)
  const rotation = viewRotation?.page === currentPage ? viewRotation.degrees : 0
  const sideways = rotation % 180 !== 0
  const pageRatio =
    pageImage?.pageWidth && pageImage.pageHeight ? pageImage.pageWidth / pageImage.pageHeight : A4_RATIO

  const selectFromImage = (highlight: OcrHighlight) => {
    setSelected({ page: currentPage, highlight })
    textPaneRef.current
      ?.querySelector(`[data-block-id="${highlight.blockId}"]`)
      ?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }

  const activeBoxes = useMemo(
    () =>
      normalizeBoxes(highlightBoxes).filter((box) => (box.page ?? startPage) === currentPage),
    [highlightBoxes, currentPage, startPage],
  )

  const ocrPendingForHighlight = hasQuoteOnCurrentPage && ocrForPage === null

  const displayBoxes = useMemo(() => {
    // Chờ dữ liệu OCR trang tải xong trước khi vẽ khung để tránh nháy khoanh cả bảng/trang
    if (ocrPendingForHighlight) return []
    return resolveCitationHighlightBoxes(
      currentPage === startPage ? ocrPage : null,
      activeBoxes,
      currentPage === startPage ? quoteSnippet : null,
      pageImage ? { width: pageImage.pageWidth, height: pageImage.pageHeight } : null,
    )
  }, [ocrPendingForHighlight, ocrPage, activeBoxes, quoteSnippet, currentPage, startPage, pageImage])

  const scrollToFirstHighlight = useCallback(() => {
    firstHighlightRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [])

  useEffect(() => {
    if (displayBoxes.length > 0 && pageImage) {
      firstHighlightRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }, [displayBoxes, pageImage])

  const goPage = (delta: number) => {
    setCurrentPage((p) => {
      const next = p + delta
      if (next < 1) return 1
      if (totalPages > 0 && next > totalPages) return totalPages
      return next
    })
  }

  const changeZoom = (dir: 1 | -1) => {
    const idx = ZOOM_STEPS.indexOf(zoom)
    const next = ZOOM_STEPS[clamp(idx + dir, 0, ZOOM_STEPS.length - 1)]
    setZoom(next)
  }

  const openRawFile = async () => {
    try {
      const url = await workspaceService.fetchRawDocumentBlob(workspaceId, contentId)
      window.open(url, '_blank', 'noopener')
      // Cho tab mới đủ thời gian đọc blob rồi mới giải phóng
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (err) {
      setError(getErrorMessage(err, 'Không mở được file gốc'))
    }
  }

  const scopeLabel =
    sourceScope === 'KNOWLEDGE' ? 'Quy định nội bộ' : sourceScope === 'WORKSPACE' ? 'Hồ sơ vay DMS' : null

  const scopeBadgeClass =
    sourceScope === 'KNOWLEDGE'
      ? 'border-brand/25 bg-platinum text-brand'
      : 'border-accent/60 bg-champagne-light text-heading'

  const ocrSummary = ocrForPage?.response?.ocr_summary ?? null

  const toolbarControls = (
    <>
      {!textDocument && (
        <>
          <div className="inline-flex items-center gap-0.5">
            <button
              type="button"
              onClick={() => goPage(-1)}
              disabled={currentPage <= 1}
              title="Trang trước"
              aria-label="Trang trước"
              className="rounded p-1 text-muted hover:bg-surface hover:text-heading disabled:opacity-35 disabled:hover:bg-transparent cursor-pointer disabled:cursor-default"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            {comparing && totalPages > 0 ? (
              <select
                value={currentPage}
                onChange={(e) => setCurrentPage(Number(e.target.value))}
                aria-label="Chọn trang"
                className="max-w-[11rem] rounded border border-transparent bg-transparent px-1 py-0.5 text-xs font-medium tabular-nums text-body outline-none hover:border-line hover:bg-surface focus:border-brand cursor-pointer"
              >
                {Array.from({ length: totalPages }, (_, i) => (
                  <option key={i + 1} value={i + 1}>
                    {formatOcrPageOptionLabel(i + 1, ocrSummary)} / {totalPages}
                  </option>
                ))}
              </select>
            ) : (
              <span className="min-w-[3.25rem] text-center tabular-nums">
                {currentPage}
                {totalPages > 0 ? ` / ${totalPages}` : ''}
              </span>
            )}
            <button
              type="button"
              onClick={() => goPage(1)}
              disabled={totalPages > 0 && currentPage >= totalPages}
              title="Trang sau"
              aria-label="Trang sau"
              className="rounded p-1 text-muted hover:bg-surface hover:text-heading disabled:opacity-35 disabled:hover:bg-transparent cursor-pointer disabled:cursor-default"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>

          <span className="mx-0.5 h-3.5 w-px bg-line/80" aria-hidden="true" />
        </>
      )}

      <div className="inline-flex items-center gap-0.5">
        <button
          type="button"
          onClick={() => changeZoom(-1)}
          disabled={zoom <= ZOOM_STEPS[0]}
          title="Thu nhỏ"
          aria-label="Thu nhỏ"
          className="rounded p-1 text-muted hover:bg-surface hover:text-heading disabled:opacity-35 disabled:hover:bg-transparent cursor-pointer disabled:cursor-default"
        >
          <Minus className="h-3.5 w-3.5" />
        </button>
        <span className="w-10 text-center tabular-nums">{zoom}%</span>
        <button
          type="button"
          onClick={() => changeZoom(1)}
          disabled={zoom >= ZOOM_STEPS[ZOOM_STEPS.length - 1]}
          title="Phóng to"
          aria-label="Phóng to"
          className="rounded p-1 text-muted hover:bg-surface hover:text-heading disabled:opacity-35 disabled:hover:bg-transparent cursor-pointer disabled:cursor-default"
        >
          <Plus className="h-3.5 w-3.5" />
        </button>
      </div>

      {!textDocument && (
        <button
          type="button"
          onClick={() => setViewRotation({ page: currentPage, degrees: (rotation + 90) % 360 })}
          title="Xoay ảnh khi xem (không đổi tài liệu)"
          aria-label="Xoay ảnh"
          className="rounded p-1 text-muted hover:bg-surface hover:text-heading cursor-pointer"
        >
          <RotateCw className="h-3.5 w-3.5" />
        </button>
      )}

      {canCompare && (
        <button
          type="button"
          onClick={() => onSideBySideChange(!sideBySide)}
          aria-pressed={sideBySide}
          className={`${comparing ? 'ml-1' : 'ml-auto'} inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium transition-colors cursor-pointer ${
            sideBySide ? 'bg-brand text-white' : 'text-brand hover:bg-surface'
          }`}
        >
          <Columns2 className="h-3.5 w-3.5" />
          {sideBySide ? 'Thu gọn' : 'Xem song song'}
        </button>
      )}

      <button
        type="button"
        onClick={openRawFile}
        title={textDocument ? 'Mở tệp gốc' : 'Mở PDF gốc'}
        aria-label={textDocument ? 'Mở tệp gốc' : 'Mở PDF gốc'}
        className={`${canCompare || comparing ? '' : 'ml-auto '}rounded p-1 text-muted hover:bg-surface hover:text-heading cursor-pointer`}
      >
        <ExternalLink className="h-3.5 w-3.5" />
      </button>
    </>
  )

  return (
    <div className="flex h-full min-h-0 flex-col bg-surface">
      {/* Header + Toolbar: gộp thành 1 thanh duy nhất khi xem song song toàn màn hình */}
      <div className="sticky top-0 z-10 border-b border-line bg-surface-elevated">
        {comparing ? (
          <div className="flex items-center gap-2 px-3 py-2">
            {onBackToSearch && (
              <button
                type="button"
                onClick={onBackToSearch}
                title="Quay lại tra cứu nguồn"
                aria-label="Quay lại tra cứu nguồn"
                className="shrink-0 rounded-md p-1 text-muted hover:bg-surface hover:text-heading cursor-pointer"
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
            )}
            <p
              className="min-w-0 flex-1 truncate text-sm font-semibold text-heading"
              title={[docTitle, documentType].filter(Boolean).join(' — ') || undefined}
            >
              {docTitle || 'Tài liệu gốc'}
            </p>
            {scopeLabel && (
              <span
                className={`hidden shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold lg:inline-flex ${scopeBadgeClass}`}
              >
                {scopeLabel}
              </span>
            )}
            <span className="mx-0.5 h-4 w-px bg-line/80" aria-hidden="true" />
            <div className="flex shrink-0 items-center gap-1 text-xs text-body">
              {toolbarControls}
            </div>
            <button
              type="button"
              onClick={onClose}
              title="Đóng"
              aria-label="Đóng"
              className="shrink-0 rounded-md p-1 text-muted hover:bg-surface hover:text-heading cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <>
            <div className="flex items-center gap-1.5 px-3 pt-2 pb-1">
              {onBackToSearch && (
                <button
                  type="button"
                  onClick={onBackToSearch}
                  title="Quay lại tra cứu nguồn"
                  aria-label="Quay lại tra cứu nguồn"
                  className="-ml-1 shrink-0 rounded-md p-1 text-muted hover:bg-surface hover:text-heading cursor-pointer"
                >
                  <ArrowLeft className="h-4 w-4" />
                </button>
              )}
              <p
                className="min-w-0 flex-1 truncate text-sm font-semibold text-heading"
                title={[docTitle, documentType].filter(Boolean).join(' — ') || undefined}
              >
                {docTitle || 'Tài liệu gốc'}
              </p>
              {scopeLabel && (
                <span
                  className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${scopeBadgeClass}`}
                >
                  {scopeLabel}
                </span>
              )}
              <button
                type="button"
                onClick={onClose}
                title="Đóng"
                aria-label="Đóng"
                className="-mr-1 shrink-0 rounded-md p-1 text-muted hover:bg-surface hover:text-heading cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex items-center gap-1 px-2.5 pb-1.5 text-xs text-body">
              {toolbarControls}
            </div>
          </>
        )}
      </div>

      <div className="flex min-h-0 flex-1">
      {/* Page area */}
      <div className="min-h-0 min-w-0 flex-1 overflow-auto p-3">
        {isPageLoading && (
          <p className="py-10 text-center text-sm text-muted">Đang tải tài liệu…</p>
        )}
        {error && (
          <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        )}
        {textDocument && (
          <div
            ref={markdownContainerRef}
            className="mx-auto max-w-3xl rounded-xl border border-line bg-surface-elevated p-5 shadow-xs select-text"
            style={{ zoom: zoom / 100 }}
          >
            {textDocument.isMarkdown ? (
              renderedMarkdown
            ) : (
              <pre className="whitespace-pre-wrap break-words font-sans leading-relaxed text-body">
                {textDocument.text}
              </pre>
            )}
          </div>
        )}
        {!textDocument && activePageImage && (
          // Khung ngoài giữ chỗ theo hướng đang xem; ảnh và lớp tô nằm chung khung trong nên xoay cùng nhau
          <div
            className="relative mx-auto"
            style={{ width: `${zoom}%`, aspectRatio: sideways ? String(1 / pageRatio) : undefined }}
          >
            <div
              className={`border border-line bg-surface-elevated shadow-md ${sideways ? 'absolute left-1/2 top-1/2' : 'relative'}`}
              style={{
                width: sideways ? `${pageRatio * 100}%` : '100%',
                transform: sideways
                  ? `translate(-50%, -50%) rotate(${rotation}deg)`
                  : rotation
                    ? `rotate(${rotation}deg)`
                    : undefined,
              }}
            >
              <img
                src={activePageImage.objectUrl}
                alt={`Trang ${currentPage}`}
                className="block h-auto w-full select-none"
                draggable={false}
                onLoad={scrollToFirstHighlight}
              />
              <div className="pointer-events-none absolute inset-0">
                {displayBoxes.map((rect, idx) => (
                  <div
                    key={`${idx}-${rect[0].toFixed(4)}-${rect[1].toFixed(4)}`}
                    ref={idx === 0 ? firstHighlightRef : undefined}
                    style={boxStyle(rect)}
                    className="absolute rounded-xs bg-amber-400/25 ring-2 ring-amber-500 shadow-xs"
                  />
                ))}
                {comparing &&
                  ocrPage?.blocks.map((block) => {
                    const box = block.bbox_norm
                    if (!box) return null
                    return (
                      <button
                        key={block.block_id}
                        type="button"
                        aria-label={`Xem văn bản của khối ${block.paragraph_index + 1}`}
                        onClick={() => selectFromImage({ blockId: block.block_id, box })}
                        style={boxStyle(box)}
                        className="pointer-events-auto absolute cursor-pointer hover:bg-sky-400/10"
                      />
                    )
                  })}
                {comparing && activeOcr && (
                  <div
                    data-testid="ocr-highlight"
                    style={boxStyle(activeOcr.box)}
                    className="absolute rounded-xs bg-sky-400/20 ring-2 ring-sky-600"
                  />
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      {comparing && (
        <div ref={textPaneRef} className="min-h-0 min-w-0 flex-1 overflow-auto border-l border-line bg-surface-elevated">
          <OcrTextPane
            response={ocrForPage?.response ?? null}
            error={ocrForPage?.error ?? null}
            activeBlockId={activeOcr?.blockId ?? null}
            onHover={(highlight) => setHovered(highlight ? { page: currentPage, highlight } : null)}
            onSelect={(highlight) => {
              setHovered(null)
              setSelected({ page: currentPage, highlight })
            }}
          />
        </div>
      )}
      </div>

      {/* Quote footer */}
      {quoteSnippet && (
        <div className="border-t-2 border-amber-400/80 bg-surface-elevated">
          <button
            type="button"
            onClick={() => setQuoteOpen((v) => !v)}
            className="flex w-full items-center justify-between px-3 py-2 text-xs font-semibold text-heading cursor-pointer"
          >
            <span>Trích dẫn nguyên văn</span>
            <span className="font-normal text-muted">{quoteOpen ? 'Thu gọn' : 'Mở rộng'}</span>
          </button>
          {quoteOpen && (
            <div className="px-3 pb-3">
              <blockquote className="max-h-36 overflow-auto rounded-lg border border-amber-300/80 border-l-4 border-l-amber-500 bg-amber-50 px-3.5 py-2.5 text-[13px] font-medium leading-relaxed text-heading select-text">
                {quoteSnippet}
              </blockquote>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
