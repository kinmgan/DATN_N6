import { useState } from 'react'
import { Upload } from 'lucide-react'
import type { KnowledgeCategoryOut } from '@/services/knowledgeService'
import { getApiErrorMessage, knowledgeService } from '@/services/knowledgeService'
import { Button, ErrorAlert, Input, Modal, Select } from '@/components/ui/primitives'

interface Props {
  categories: KnowledgeCategoryOut[]
  onClose: () => void
  onCreated: () => void
}

export function UploadDocumentModal({ categories, onClose, onCreated }: Props) {
  const [categoryId, setCategoryId] = useState(categories[0]?.knowledge_category_id ?? '')
  const [title, setTitle] = useState('')
  const [effectiveDate, setEffectiveDate] = useState('')
  const [expiryDate, setExpiryDate] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async () => {
    if (!categoryId) {
      setError('Vui lòng chọn danh mục.')
      return
    }
    if (!title.trim()) {
      setError('Vui lòng nhập tiêu đề tài liệu.')
      return
    }
    if (!file) {
      setError('Vui lòng chọn tệp tài liệu để tải lên.')
      return
    }
    if (effectiveDate && expiryDate && expiryDate < effectiveDate) {
      setError('Ngày hết hiệu lực phải lớn hơn hoặc bằng ngày có hiệu lực.')
      return
    }

    setError('')
    setLoading(true)
    try {
      await knowledgeService.createDocument({
        knowledge_category_id: categoryId,
        title: title.trim(),
        file,
        effective_date: effectiveDate || undefined,
        expiry_date: expiryDate || undefined,
      })
      onCreated()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal title="Tải lên tài liệu tri thức mới" onClose={onClose}>
      <div className="space-y-4">
        {error && <ErrorAlert message={error} />}

        <Select
          label="Danh mục"
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value)}
          disabled={loading}
        >
          <option value="">-- Chọn danh mục --</option>
          {categories.map((cat) => (
            <option key={cat.knowledge_category_id} value={cat.knowledge_category_id}>
              {cat.title}
            </option>
          ))}
        </Select>

        <Input
          label="Tiêu đề tài liệu"
          placeholder="Ví dụ: Quy chế cấp tín dụng doanh nghiệp 2026"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          disabled={loading}
        />

        <div className="grid grid-cols-2 gap-3">
          <Input
            label="Ngày có hiệu lực"
            type="date"
            value={effectiveDate}
            onChange={(e) => setEffectiveDate(e.target.value)}
            disabled={loading}
          />
          <Input
            label="Ngày hết hiệu lực"
            type="date"
            value={expiryDate}
            onChange={(e) => setExpiryDate(e.target.value)}
            disabled={loading}
          />
        </div>

        <div className="space-y-1">
          <label className="block text-xs font-medium text-muted">
            Tệp đính kèm (PDF, Word/DOCX, PNG/JPEG/TIFF, TXT/MD/CSV — tối đa 25 MB)
          </label>
          <input
            type="file"
            accept=".pdf,.docx,.doc,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp,.txt,.md,.csv"
            onChange={(e) => {
              const selected = e.target.files?.[0] ?? null
              setFile(selected)
              if (selected && !title.trim()) {
                setTitle(selected.name.replace(/\.[^.]+$/, ''))
              }
            }}
            disabled={loading}
            className="w-full text-sm text-body file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-line file:text-xs file:font-medium file:bg-surface file:text-heading hover:file:bg-page cursor-pointer"
          />
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Hủy
          </Button>
          <Button onClick={handleSubmit} loading={loading}>
            <Upload className="w-4 h-4" /> Tải lên
          </Button>
        </div>
      </div>
    </Modal>
  )
}
