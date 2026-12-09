import { useState } from 'react'
import { Button, ErrorAlert, Input, Modal, Select } from '@/components/ui/primitives'
import { appraisalTemplatesService, getErrorMessage, type PageOut } from '@/services/appraisalTemplatesService'
import { SHOW_CONDITION_LABEL } from './labels'

interface Props {
  templateId: string
  page?: PageOut
  onClose: () => void
  onDone: () => void
}

export function PageFormModal({ templateId, page, onClose, onDone }: Props) {
  const [title, setTitle] = useState(page?.title ?? '')
  const [condition, setCondition] = useState<string>(page?.show_condition ?? '')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const submit = async () => {
    if (!title.trim()) {
      setError('Vui lòng nhập tiêu đề trang.')
      return
    }
    setLoading(true)
    setError('')
    const body = { title: title.trim(), show_condition: (condition || null) as 'HAS_COLLATERAL' | null }
    try {
      if (page) await appraisalTemplatesService.updatePage(page.page_id, body)
      else await appraisalTemplatesService.createPage(templateId, body)
      onDone()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal title={page ? 'Sửa trang' : 'Thêm trang'} onClose={onClose}>
      <div className="space-y-4">
        {error && <ErrorAlert message={error} />}
        <Input label="Tiêu đề trang" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} />
        <Select label="Điều kiện hiển thị" value={condition} onChange={(e) => setCondition(e.target.value)}>
          <option value="">Luôn hiển thị</option>
          {Object.entries(SHOW_CONDITION_LABEL).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </Select>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Hủy</Button>
          <Button onClick={submit} loading={loading}>{page ? 'Lưu' : 'Thêm'}</Button>
        </div>
      </div>
    </Modal>
  )
}
