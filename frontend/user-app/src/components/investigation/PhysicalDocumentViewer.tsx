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
import type { WorkspaceDocumentOcrPageResponse } from '@shared/index'
import { getErrorMessage } from '@/lib/api-client'
import { workspaceService } from '@/services/workspace.service'
import { OcrPageStatusBar, OcrTextPane, type OcrHighlight } from './OcrTextPane'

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
  onBackToSearch: () => void
  onClose: () => void
}

interface PageImage {
  objectUrl: string
  pageWidth: number
  pageHeight: number
  totalPages: number
}

interface NormalizedBox {
  page: number | null
  x0: number
  y0: number
  x1: number
  y1: number
  pageWidth: number | null
  pageHeight: number | null
}

const ZOOM_STEPS = [75, 100, 125, 150, 200]

function toNumber(value: unknown): number | null {
  const n = typeof value === 'string' ? Number(value) : value
  return typeof n === 'number' && Number.isFinite(n) ? n : null
}

function normalizeBoxes(raw: Array<Record<string, unknown>> | null | undefined): NormalizedBox[] {
  if (!raw) return []
  const result: NormalizedBox[] = []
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
  const [zoom, setZoom] = useState(100)
  const [pageImage, setPageImage] = useState<PageImage | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [quoteOpen, setQuoteOpen] = useState(true)
  const firstHighlightRef = useRef<HTMLDivElement | null>(null)
  const textPaneRef = useRef<HTMLDivElement | null>(null)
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

  // Lưu ý: parent cần đặt `key` theo tài liệu/trang/chunk để reset khi đổi trích dẫn (xem WorkspaceSidePanel)
  // Tải ảnh trang; revoke object URL cũ khi đổi trang / unmount
  useEffect(() => {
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
        setPageImage(img)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setPageImage(null)
          setError(getErrorMessage(err, 'Không tải được trang tài liệu gốc'))
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
      if (createdUrl) URL.revokeObjectURL(createdUrl)
    }
  }, [workspaceId, contentId, currentPage])

  // Lần đầu gọi để biết loại tệp (có hiện nút xem song song không), sau đó chỉ gọi khi đang xem song song
  const needOcr = sideBySide || mediaKind === null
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
      })
    return () => {
      cancelled = true
    }
  }, [workspaceId, contentId, currentPage, needOcr, onSideBySideChange])

  const totalPages = pageImage?.totalPages || 0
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

  const scrollToFirstHighlight = useCallback(() => {
    firstHighlightRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [])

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

  return (
    <div className="flex h-full min-h-0 flex-col bg-surface">
      {/* Header + Toolbar */}
      <div className="sticky top-0 z-10 border-b border-line bg-surface-elevated">
        <div className="flex items-center gap-1.5 px-2.5 py-2">
          <button
            type="button"
            onClick={onBackToSearch}
            title="Quay lại tra cứu nguồn"
            aria-label="Quay lại tra cứu nguồn"
            className="shrink-0 rounded-md p-1 text-muted hover:bg-surface hover:text-heading"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>
          <p
            className="min-w-0 flex-1 truncate text-sm font-semibold text-heading"
            title={[docTitle, documentType].filter(Boolean).join(' — ') || undefined}
          >
            {docTitle || 'Tài liệu gốc'}
          </p>
          {scopeLabel && (
            <span className="shrink-0 rounded-full bg-champagne-light px-2 py-0.5 text-[11px] font-medium text-bronze">
              {scopeLabel}
            </span>
          )}
          <button
            type="button"
            onClick={onClose}
            title="Đóng"
            aria-label="Đóng"
            className="shrink-0 rounded-md p-1 text-muted hover:bg-surface hover:text-heading"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex items-center gap-1 border-t border-line/60 px-2.5 py-1 text-xs text-body">
          <div className="inline-flex items-center gap-0.5">
            <button
              type="button"
              onClick={() => goPage(-1)}
              disabled={currentPage <= 1}
              title="Trang trước"
              aria-label="Trang trước"
              className="rounded p-1 text-muted hover:bg-surface hover:text-heading disabled:opacity-35 disabled:hover:bg-transparent"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span className="min-w-[3.5rem] text-center tabular-nums">
              {currentPage}
              {totalPages > 0 ? ` / ${totalPages}` : ''}
            </span>
            <button
              type="button"
              onClick={() => goPage(1)}
              disabled={totalPages > 0 && currentPage >= totalPages}
              title="Trang sau"
              aria-label="Trang sau"
              className="rounded p-1 text-muted hover:bg-surface hover:text-heading disabled:opacity-35 disabled:hover:bg-transparent"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>

          <span className="mx-1 h-3.5 w-px bg-line" aria-hidden="true" />

          <div className="inline-flex items-center gap-0.5">
            <button
              type="button"
              onClick={() => changeZoom(-1)}
              disabled={zoom <= ZOOM_STEPS[0]}
              title="Thu nhỏ"
              aria-label="Thu nhỏ"
              className="rounded p-1 text-muted hover:bg-surface hover:text-heading disabled:opacity-35 disabled:hover:bg-transparent"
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
              className="rounded p-1 text-muted hover:bg-surface hover:text-heading disabled:opacity-35 disabled:hover:bg-transparent"
            >
              <Plus className="h-3.5 w-3.5" />
            </button>
          </div>

          <button
            type="button"
            onClick={() => setViewRotation({ page: currentPage, degrees: (rotation + 90) % 360 })}
            title="Xoay ảnh khi xem (không đổi tài liệu)"
            aria-label="Xoay ảnh"
            className="rounded p-1 text-muted hover:bg-surface hover:text-heading"
          >
            <RotateCw className="h-3.5 w-3.5" />
          </button>

          {canCompare && (
            <button
              type="button"
              onClick={() => onSideBySideChange(!sideBySide)}
              aria-pressed={sideBySide}
              className={`ml-auto inline-flex items-center gap-1 rounded px-2 py-1 font-medium ${
                sideBySide ? 'bg-brand text-white' : 'text-brand hover:bg-surface'
              }`}
            >
              <Columns2 className="h-3.5 w-3.5" />
              Xem song song
            </button>
          )}

          <button
            type="button"
            onClick={openRawFile}
            title="Mở PDF gốc"
            aria-label="Mở PDF gốc"
            className={`${canCompare ? '' : 'ml-auto '}rounded p-1 text-muted hover:bg-surface hover:text-heading`}
          >
            <ExternalLink className="h-3.5 w-3.5" />
          </button>
        </div>

        {comparing && (
          <OcrPageStatusBar
            page={ocrPage}
            summary={ocrForPage?.response?.ocr_summary ?? null}
            currentPage={currentPage}
            totalPages={totalPages}
            onSelectPage={setCurrentPage}
          />
        )}
      </div>

      <div className="flex min-h-0 flex-1">
      {/* Page area */}
      <div className="min-h-0 min-w-0 flex-1 overflow-auto p-3">
        {loading && !pageImage && <p className="py-10 text-center text-sm text-muted">Đang tải trang…</p>}
        {error && (
          <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        )}
        {pageImage && (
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
                src={pageImage.objectUrl}
                alt={`Trang ${currentPage}`}
                className="block h-auto w-full select-none"
                draggable={false}
                onLoad={scrollToFirstHighlight}
              />
              <div className="pointer-events-none absolute inset-0">
                {activeBoxes.map((box, idx) => {
                  const pw = box.pageWidth || pageImage.pageWidth
                  const ph = box.pageHeight || pageImage.pageHeight
                  if (!pw || !ph) return null
                  const leftPct = clamp((box.x0 / pw) * 100, 0, 100)
                  const topPct = clamp((box.y0 / ph) * 100, 0, 100)
                  const widthPct = clamp(((box.x1 - box.x0) / pw) * 100, 1, 100 - leftPct)
                  const heightPct = clamp(((box.y1 - box.y0) / ph) * 100, 1, 100 - topPct)
                  return (
                    <div
                      key={`${idx}-${box.x0}-${box.y0}`}
                      ref={idx === 0 ? firstHighlightRef : undefined}
                      style={{
                        left: `${leftPct}%`,
                        top: `${topPct}%`,
                        width: `${widthPct}%`,
                        height: `${heightPct}%`,
                      }}
                      className="absolute rounded-xs ring-2 ring-amber-500"
                    />
                  )
                })}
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
        <div className="border-t border-line bg-surface-elevated">
          <button
            type="button"
            onClick={() => setQuoteOpen((v) => !v)}
            className="flex w-full items-center justify-between px-3 py-1.5 text-xs font-medium text-heading"
          >
            <span>Trích dẫn nguyên văn</span>
            <span className="text-muted">{quoteOpen ? 'Thu gọn' : 'Mở rộng'}</span>
          </button>
          {quoteOpen && (
            <p className="max-h-32 overflow-auto border-l-4 border-amber-500 bg-amber-50 px-3 py-2 text-xs text-body select-text">
              {quoteSnippet}
            </p>
          )}
        </div>
      )}
    </div>
  )
}
