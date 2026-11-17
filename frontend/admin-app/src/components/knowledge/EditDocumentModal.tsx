import { useState } from 'react'
import type { KnowledgeCategoryOut, KnowledgeDocumentListItemOut } from '@/services/knowledgeService'
import { getApiErrorMessage, knowledgeService } from '@/services/knowledgeService'
import { Button, ErrorAlert, Modal, Select } from '@/components/ui/primitives'

interface Props {
  document: KnowledgeDocumentListItemOut
  categories: KnowledgeCategoryOut[]
  onClose: () => void
  onUpdated: () => void
}

export function EditDocumentModal({ document, categories, onClose, onUpdated }: Props) {
  const [categoryId, setCategoryId] = useState(document.knowledge_category_id)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSave = async () => {
    if (!categoryId) {
      setError('Vui lòng chọn danh mục.')
      return
    }
    setError('')
    setLoading(true)
    try {
      await knowledgeService.updateDocumentCategory(document.doc_id, categoryId)
      onUpdated()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal title="Đổi danh mục tài liệu" onClose={onClose}>
      <div className="space-y-4">
        {error && <ErrorAlert message={error} />}

        <div className="text-sm text-body">
          Tài liệu: <strong className="text-heading">{document.latest_version?.title ?? document.doc_id}</strong>
        </div>

        <Select
          label="Danh mục mới"
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value)}
          disabled={loading}
        >
          {categories.map((cat) => (
            <option key={cat.knowledge_category_id} value={cat.knowledge_category_id}>
              {cat.title}
            </option>
          ))}
        </Select>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Hủy
          </Button>
          <Button onClick={handleSave} loading={loading}>
            Lưu thay đổi
          </Button>
        </div>
      </div>
    </Modal>
  )
}
