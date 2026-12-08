import { useState } from 'react'
import type { OverviewTemplate } from '@shared/index'
import { Button, ErrorAlert, Input, Modal } from '@/components/ui/primitives'
import { describeOverviewError, overviewTemplatesService } from '@/services/overviewTemplatesService'

const NAME_MAX = 200

interface Props {
  /** Có = sửa, không có = tạo mới */
  template?: OverviewTemplate
  onClose: () => void
  onSaved: (saved: OverviewTemplate) => void
}

export function TemplateFormModal({ template, onClose, onSaved }: Props) {
  const [name, setName] = useState(template?.name ?? '')
  const [description, setDescription] = useState(template?.description ?? '')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const trimmedName = name.trim()

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!trimmedName) {
      setError('Vui lòng nhập tên mẫu.')
      return
    }
    setError('')
    setLoading(true)
    try {
      const body = { name: trimmedName, description: description.trim() || null }
      const saved = template
        ? await overviewTemplatesService.update(template.template_id, body)
        : await overviewTemplatesService.create(body)
      onSaved(saved)
    } catch (err: unknown) {
      setError(describeOverviewError(err, 'Không thể lưu mẫu tổng quan. Vui lòng thử lại.'))
      setLoading(false)
    }
  }

  return (
    <Modal title={template ? 'Sửa mẫu tổng quan' : 'Tạo mẫu tổng quan'} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        {error && <ErrorAlert message={error} />}
        <Input
          label="Tên mẫu *"
          value={name}
          maxLength={NAME_MAX}
          autoFocus
          placeholder="Ví dụ: Mẫu tờ trình tín dụng cá nhân"
          onChange={(e) => setName(e.target.value)}
        />
        <div className="space-y-1">
          <label className="block text-xs font-medium text-muted">Mô tả</label>
          <textarea
            value={description}
            rows={3}
            placeholder="Mô tả ngắn về mục đích sử dụng của mẫu"
            onChange={(e) => setDescription(e.target.value)}
            className="w-full px-3 py-2 rounded-lg bg-page border border-line text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand transition"
          />
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={loading}>
            Hủy
          </Button>
          <Button type="submit" loading={loading}>
            {template ? 'Lưu thay đổi' : 'Tạo mẫu'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
