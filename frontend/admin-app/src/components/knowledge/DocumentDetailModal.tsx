import { useCallback, useEffect, useState } from 'react'
import { Check, Pencil, Plus, RotateCw, Trash2, Upload, X } from 'lucide-react'
import type {
  KnowledgeDocumentDetailOut,
  KnowledgeVersionDetailOut,
} from '@/services/knowledgeService'
import { getApiErrorMessage, knowledgeService } from '@/services/knowledgeService'
import { Badge, Button, ErrorAlert, Input, Spinner } from '@/components/ui/primitives'

interface Props {
  docId: string
  onClose: () => void
  onChanged: () => void
}

export function DocumentDetailModal({ docId, onClose, onChanged }: Props) {
  const [detail, setDetail] = useState<KnowledgeDocumentDetailOut | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  // Upload new version state
  const [showUpload, setShowUpload] = useState(false)
  const [newTitle, setNewTitle] = useState('')
  const [newEff, setNewEff] = useState('')
  const [newExp, setNewExp] = useState('')
  const [newFile, setNewFile] = useState<File | null>(null)

  // Edit version state
  const [editingVerId, setEditingVerId] = useState<string | null>(null)
  const [editTitle, setEditTitle] = useState('')
  const [editEff, setEditEff] = useState('')
  const [editExp, setEditExp] = useState('')

  const loadDetail = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const res = await knowledgeService.getDocument(docId)
      setDetail(res)
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [docId])

  useEffect(() => {
    loadDetail()
  }, [loadDetail])

  const handleUploadVersion = async () => {
    if (!newTitle.trim() || !newFile) {
      setError('Vui lòng nhập tiêu đề và chọn tệp cho phiên bản mới.')
      return
    }
    setError('')
    setBusy(true)
    try {
      await knowledgeService.uploadVersion(docId, {
        title: newTitle.trim(),
        file: newFile,
        effective_date: newEff || undefined,
        expiry_date: newExp || undefined,
      })
      setShowUpload(false)
      setNewTitle('')
      setNewEff('')
      setNewExp('')
      setNewFile(null)
      await loadDetail()
      onChanged()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const startEditVersion = (ver: KnowledgeVersionDetailOut) => {
    setEditingVerId(ver.version_id)
    setEditTitle(ver.title)
    setEditEff(ver.effective_date ?? '')
    setEditExp(ver.expiry_date ?? '')
    setError('')
  }

  const handleSaveVersion = async (versionId: string) => {
    if (!editTitle.trim()) {
      setError('Tiêu đề phiên bản không được để trống.')
      return
    }
    setError('')
    setBusy(true)
    try {
      await knowledgeService.updateVersion(versionId, {
        title: editTitle.trim(),
        effective_date: editEff || null,
        expiry_date: editExp || null,
      })
      setEditingVerId(null)
      await loadDetail()
      onChanged()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const handleDeleteVersion = async (versionId: string) => {
    setError('')
    setBusy(true)
    try {
      await knowledgeService.deleteVersion(versionId)
      await loadDetail()
      onChanged()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const handleRetryIngest = async (versionId: string) => {
    setError('')
    setBusy(true)
    try {
      await knowledgeService.retryIngestVersion(versionId)
      await loadDetail()
      onChanged()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="w-full max-w-2xl bg-page border border-line rounded-xl shadow-2xl max-h-[85vh] flex flex-col">
        <div className="flex items-center justify-between p-5 border-b border-line bg-surface rounded-t-xl">
          <div>
            <h2 className="text-base font-semibold font-heading text-heading">
              Chi tiết & Lịch sử phiên bản
            </h2>
            {detail && (
              <p className="text-xs text-muted mt-0.5">Danh mục: {detail.category_title}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-muted hover:text-heading transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-5 overflow-y-auto space-y-4">
          {error && <ErrorAlert message={error} />}

          {loading ? (
            <div className="flex justify-center py-10">
              <Spinner />
            </div>
          ) : detail ? (
            <>
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-heading">
                  Danh sách phiên bản ({detail.versions.length})
                </span>
                <Button variant="outline" onClick={() => setShowUpload((v) => !v)} disabled={busy}>
                  <Plus className="w-4 h-4" /> Tải lên phiên bản mới
                </Button>
              </div>

              {showUpload && (
                <div className="p-4 rounded-xl bg-surface border border-line space-y-3">
                  <Input
                    label="Tiêu đề phiên bản mới"
                    value={newTitle}
                    onChange={(e) => setNewTitle(e.target.value)}
                    disabled={busy}
                  />
                  <div className="grid grid-cols-2 gap-3">
                    <Input
                      label="Ngày có hiệu lực"
                      type="date"
                      value={newEff}
                      onChange={(e) => setNewEff(e.target.value)}
                      disabled={busy}
                    />
                    <Input
                      label="Ngày hết hiệu lực"
                      type="date"
                      value={newExp}
                      onChange={(e) => setNewExp(e.target.value)}
                      disabled={busy}
                    />
                  </div>
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp,.txt,.md,.csv"
                    onChange={(e) => setNewFile(e.target.files?.[0] ?? null)}
                    disabled={busy}
                    className="w-full text-sm text-body file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-line file:text-xs file:font-medium file:bg-page file:text-heading cursor-pointer"
                  />
                  <div className="flex justify-end gap-2">
                    <Button variant="ghost" onClick={() => setShowUpload(false)} disabled={busy}>
                      Hủy
                    </Button>
                    <Button onClick={handleUploadVersion} loading={busy}>
                      <Upload className="w-4 h-4" /> Lưu phiên bản
                    </Button>
                  </div>
                </div>
              )}

              <div className="space-y-3">
                {detail.versions.map((ver) => {
                  const isEditing = editingVerId === ver.version_id
                  return (
                    <div
                      key={ver.version_id}
                      className="p-4 rounded-xl bg-surface border border-line space-y-2"
                    >
                      {isEditing ? (
                        <div className="space-y-3">
                          <Input
                            label="Tiêu đề"
                            value={editTitle}
                            onChange={(e) => setEditTitle(e.target.value)}
                            disabled={busy}
                          />
                          <div className="grid grid-cols-2 gap-3">
                            <Input
                              label="Ngày có hiệu lực"
                              type="date"
                              value={editEff}
                              onChange={(e) => setEditEff(e.target.value)}
                              disabled={busy}
                            />
                            <Input
                              label="Ngày hết hiệu lực"
                              type="date"
                              value={editExp}
                              onChange={(e) => setEditExp(e.target.value)}
                              disabled={busy}
                            />
                          </div>
                          <div className="flex justify-end gap-2">
                            <Button
                              variant="ghost"
                              onClick={() => setEditingVerId(null)}
                              disabled={busy}
                            >
                              Hủy
                            </Button>
                            <Button onClick={() => handleSaveVersion(ver.version_id)} loading={busy}>
                              <Check className="w-4 h-4" /> Lưu
                            </Button>
                          </div>
                        </div>
                      ) : (
                        <div className="flex items-start justify-between gap-3">
                          <div className="space-y-1 min-w-0">
                            <div className="flex items-center gap-2 flex-wrap">
                              <Badge variant="blue">v{ver.version_number}</Badge>
                              <span className="font-medium text-heading text-sm">{ver.title}</span>
                              <Badge
                                variant={
                                  ver.content.status === 'INDEXED'
                                    ? 'emerald'
                                    : ver.content.status === 'FAILED'
                                      ? 'red'
                                      : 'amber'
                                }
                              >
                                {ver.content.status}
                              </Badge>
                            </div>
                            <div className="text-xs text-muted">
                              Hiệu lực:{' '}
                              {ver.effective_date
                                ? new Date(ver.effective_date).toLocaleDateString('vi-VN')
                                : '—'}{' '}
                              →{' '}
                              {ver.expiry_date
                                ? new Date(ver.expiry_date).toLocaleDateString('vi-VN')
                                : 'Không giới hạn'}
                              {' • '}
                              {(ver.content.file_size_bytes / 1024).toFixed(1)} KB
                            </div>
                          </div>

                          <div className="flex items-center gap-1 shrink-0">
                            {ver.content.status === 'FAILED' && (
                              <button
                                type="button"
                                onClick={() => handleRetryIngest(ver.version_id)}
                                disabled={busy}
                                className="p-1.5 rounded-md text-amber-600 hover:bg-amber-50 cursor-pointer"
                                title="Thử lại xử lý"
                              >
                                <RotateCw className="w-4 h-4" />
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => startEditVersion(ver)}
                              disabled={busy}
                              className="p-1.5 rounded-md text-muted hover:text-heading hover:bg-page cursor-pointer"
                              title="Chỉnh sửa thông tin phiên bản"
                            >
                              <Pencil className="w-4 h-4" />
                            </button>
                            {detail.versions.length > 1 && (
                              <button
                                type="button"
                                onClick={() => handleDeleteVersion(ver.version_id)}
                                disabled={busy}
                                className="p-1.5 rounded-md text-muted hover:text-red-600 hover:bg-red-50 cursor-pointer"
                                title="Xóa phiên bản"
                              >
                                <Trash2 className="w-4 h-4" />
                              </button>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
  )
}
