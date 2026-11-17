import { useState } from 'react'
import { AlertTriangle } from 'lucide-react'
import type { KnowledgeDocumentListItemOut } from '@/services/knowledgeService'
import { getApiErrorMessage, knowledgeService } from '@/services/knowledgeService'
import { Button, ErrorAlert, Modal } from '@/components/ui/primitives'

interface Props {
  document: KnowledgeDocumentListItemOut
  onClose: () => void
  onDeleted: () => void
}

export function DeleteKnowledgeModal({ document, onClose, onDeleted }: Props) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleDelete = async () => {
    setError('')
    setLoading(true)
    try {
      await knowledgeService.deleteDocument(document.doc_id)
      onDeleted()
    } catch (err) {
      setError(getApiErrorMessage(err))
      setLoading(false)
    }
  }

  return (
    <Modal title="Xác nhận xóa tài liệu" onClose={onClose}>
      <div className="space-y-4">
        {error && <ErrorAlert message={error} />}

        <div className="flex gap-3 p-4 rounded-lg bg-red-50 border border-red-200">
          <AlertTriangle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
          <div className="text-sm text-red-700 space-y-1">
            <p>
              Bạn sắp xóa tài liệu{' '}
              <strong className="text-heading">
                {document.latest_version?.title ?? document.doc_id}
              </strong>{' '}
              cùng toàn bộ {document.version_count} phiên bản liên quan.
            </p>
            <p>Thao tác này không thể hoàn tác.</p>
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Hủy
          </Button>
          <Button variant="danger" onClick={handleDelete} loading={loading}>
            Xóa tài liệu
          </Button>
        </div>
      </div>
    </Modal>
  )
}
