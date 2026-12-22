import { useEffect, useState } from 'react'
import { FileText, Landmark, X } from 'lucide-react'
import { ExternalRecordViewer } from '@/components/investigation/ExternalRecordViewer'
import { PhysicalDocumentViewer } from '@/components/investigation/PhysicalDocumentViewer'
import { DirectExternalQueryTab } from './DirectExternalQueryTab'
import { WorkspaceDocumentsTab, type InspectDocumentPayload } from './WorkspaceDocumentsTab'

export type SidePanelTarget =
  | ({ kind: 'DOCUMENT_CHUNK' } & InspectDocumentPayload)
  | { kind: 'EXTERNAL_RECORD'; recordId: string }

export interface WorkspaceSidePanelProps {
  workspaceId: string
  /** Mục tiêu mở thẳng ở chế độ viewer (vd. khi bấm trích dẫn [1], [2]); null = chế độ tra cứu */
  target?: SidePanelTarget | null
  onClose: () => void
  /** Tùy chọn override hành vi nút [ ← Quay lại Tra cứu ] (mặc định: chuyển panel sang tab search) */
  onBackToSearch?: () => void
}

type SearchTab = 'documents' | 'external'

const TABS: Array<{ value: SearchTab; label: string; icon: typeof FileText }> = [
  { value: 'documents', label: 'Tài liệu (DMS & Quy định)', icon: FileText },
  { value: 'external', label: 'Hệ thống CIC & T24', icon: Landmark },
]

export function WorkspaceSidePanel({
  workspaceId,
  target = null,
  onClose,
  onBackToSearch,
}: WorkspaceSidePanelProps) {
  const [mode, setMode] = useState<'search' | 'viewer'>(target ? 'viewer' : 'search')
  const [activeTab, setActiveTab] = useState<SearchTab>('documents')
  const [viewerTarget, setViewerTarget] = useState<SidePanelTarget | null>(target)
  const [cameFromSearch, setCameFromSearch] = useState(false)
  const [sideBySide, setSideBySide] = useState(false)

  // Khi parent truyền target mới (bấm trích dẫn) → mở thẳng viewer, không có lịch sử quay lại tra cứu
  const [prevTarget, setPrevTarget] = useState<SidePanelTarget | null>(target)
  if (target !== prevTarget) {
    setPrevTarget(target)
    if (target) {
      setViewerTarget(target)
      setCameFromSearch(false)
      setMode('viewer')
    }
  }

  // Esc đóng panel (giống các modal khác); bỏ qua khi đang gõ trong ô nhập để Esc không làm mất ngữ cảnh tìm kiếm
  useEffect(() => {
    function handleKeyDown(ev: KeyboardEvent) {
      if (ev.key !== 'Escape' || ev.defaultPrevented) return
      const el = ev.target as HTMLElement | null
      if (el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.isContentEditable)) return
      onClose()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  const backToSearch = () => {
    setSideBySide(false)
    setCameFromSearch(false)
    if (onBackToSearch) {
      onBackToSearch()
    } else {
      setMode('search')
    }
  }

  const inViewer = mode === 'viewer' && viewerTarget !== null
  const expanded = sideBySide && inViewer && viewerTarget.kind === 'DOCUMENT_CHUNK'
  const viewerBackHandler = cameFromSearch ? backToSearch : undefined

  return (
    <aside
      aria-label="Tra cứu nguồn"
      className={`print:hidden flex shrink-0 flex-col bg-surface-elevated ${
        expanded
          ? 'fixed inset-0 z-40 h-screen w-screen'
          : 'h-full w-[480px] xl:w-[600px] border-l border-line'
      }`}
    >
      {/* Search mode luôn được mount (ẩn khi ở viewer) để giữ nguyên kết quả tìm kiếm */}
      <div className={inViewer ? 'hidden' : 'flex h-full min-h-0 flex-col'}>
        <div className="flex items-center justify-between gap-2 border-b border-line/70 px-3">
          <div className="flex items-center gap-1" role="tablist" aria-label="Chế độ tra cứu">
            {TABS.map((t) => {
              const Icon = t.icon
              const active = activeTab === t.value
              return (
                <button
                  key={t.value}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setActiveTab(t.value)}
                  className={`relative inline-flex items-center gap-1.5 px-2.5 py-2.5 text-xs font-medium transition-colors cursor-pointer ${
                    active
                      ? 'text-brand'
                      : 'text-muted hover:text-heading'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">{t.label}</span>
                  {active && (
                    <span className="absolute inset-x-1 bottom-0 h-0.5 rounded-full bg-brand" />
                  )}
                </button>
              )
            })}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng"
            className="rounded-md p-1 text-muted hover:bg-surface hover:text-heading cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className={activeTab === 'documents' ? 'min-h-0 flex-1' : 'hidden'}>
          <WorkspaceDocumentsTab
            key={workspaceId}
            workspaceId={workspaceId}
            onInspectDocument={(payload) => {
              setViewerTarget({ kind: 'DOCUMENT_CHUNK', ...payload })
              setCameFromSearch(true)
              setMode('viewer')
            }}
          />
        </div>
        <div className={activeTab === 'external' ? 'min-h-0 flex-1' : 'hidden'}>
          <DirectExternalQueryTab key={workspaceId} workspaceId={workspaceId} />
        </div>
      </div>

      {inViewer && viewerTarget?.kind === 'DOCUMENT_CHUNK' && (
        <PhysicalDocumentViewer
          key={`${viewerTarget.contentId}-${viewerTarget.pageNumber}-${viewerTarget.chunkId ?? ''}`}
          workspaceId={workspaceId}
          contentId={viewerTarget.contentId}
          docTitle={viewerTarget.docTitle}
          documentType={viewerTarget.documentType}
          sourceScope={viewerTarget.sourceScope}
          initialPageNumber={viewerTarget.pageNumber}
          highlightChunkId={viewerTarget.chunkId ?? null}
          highlightBoxes={viewerTarget.boundingBoxes ?? null}
          quoteSnippet={viewerTarget.quoteSnippet ?? null}
          sideBySide={sideBySide}
          onSideBySideChange={setSideBySide}
          onBackToSearch={viewerBackHandler}
          onClose={onClose}
        />
      )}
      {inViewer && viewerTarget?.kind === 'EXTERNAL_RECORD' && (
        <ExternalRecordViewer
          key={viewerTarget.recordId}
          workspaceId={workspaceId}
          recordId={viewerTarget.recordId}
          onBackToSearch={viewerBackHandler}
          onClose={onClose}
        />
      )}
    </aside>
  )
}
