import { useState } from 'react'
import { Button, ErrorAlert, Input, Modal, Select } from '@/components/ui/primitives'
import {
  appraisalTemplatesService,
  getErrorMessage,
  type TemplateOut,
} from '@/services/appraisalTemplatesService'

interface Props {
  /** Có = sửa; không = tạo mới */
  template?: TemplateOut
  templates: TemplateOut[]
  onClose: () => void
  onDone: () => void
}

export function TemplateFormModal({ template, templates, onClose, onDone }: Props) {
  const [name, setName] = useState(template?.name ?? '')
  const [description, setDescription] = useState(template?.description ?? '')
  const [cloneFrom, setCloneFrom] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const submit = async () => {
    if (!name.trim()) {
      setError('Vui lòng nhập tên template.')
      return
    }
    setLoading(true)
    setError('')
    try {
      if (template) {
        await appraisalTemplatesService.update(template.template_id, {
          name: name.trim(),
          description: description.trim() || null,
        })
      } else {
        await appraisalTemplatesService.create({
          name: name.trim(),
          description: description.trim() || null,
          clone_from: cloneFrom || null,
        })
      }
      onDone()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal title={template ? 'Sửa template' : 'Tạo template thẩm định'} onClose={onClose}>
      <div className="space-y-4">
        {error && <ErrorAlert message={error} />}
        <Input label="Tên template" value={name} onChange={(e) => setName(e.target.value)} maxLength={200} />
        <Input label="Mô tả" value={description} onChange={(e) => setDescription(e.target.value)} />
        {!template && (
          <Select label="Nhân bản từ (tùy chọn)" value={cloneFrom} onChange={(e) => setCloneFrom(e.target.value)}>
            <option value="">Tạo trống</option>
            {templates.map((t) => (
              <option key={t.template_id} value={t.template_id}>
                {t.name}
              </option>
            ))}
          </Select>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Hủy</Button>
          <Button onClick={submit} loading={loading}>{template ? 'Lưu' : 'Tạo'}</Button>
        </div>
      </div>
    </Modal>
  )
}
