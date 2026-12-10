import { useState } from 'react'
import { Button, ErrorAlert, Input, Modal, Select } from '@/components/ui/primitives'
import {
  type AppraisalLayout,
  appraisalTemplatesService,
  getErrorMessage,
  type SectionOut,
} from '@/services/appraisalTemplatesService'
import { LAYOUT_LABEL } from './labels'

interface Props {
  pageId: string
  section?: SectionOut
  onClose: () => void
  onDone: () => void
}

export function SectionFormModal({ pageId, section, onClose, onDone }: Props) {
  const [title, setTitle] = useState(section?.title ?? '')
  const [layout, setLayout] = useState<AppraisalLayout>(section?.layout ?? 'SINGLE')
  const [instruction, setInstruction] = useState(section?.instruction ?? '')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const submit = async () => {
    if (!title.trim()) {
      setError('Vui lòng nhập tiêu đề section.')
      return
    }
    setLoading(true)
    setError('')
    const body = { title: title.trim(), layout, instruction: instruction.trim() || null }
    try {
      if (section) await appraisalTemplatesService.updateSection(section.section_id, body)
      else await appraisalTemplatesService.createSection(pageId, body)
      onDone()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal title={section ? 'Sửa section' : 'Thêm section'} onClose={onClose}>
      <div className="space-y-4">
        {error && <ErrorAlert message={error} />}
        <Input label="Tiêu đề section" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} />
        <Select label="Bố cục" value={layout} onChange={(e) => setLayout(e.target.value as AppraisalLayout)}>
          {(Object.keys(LAYOUT_LABEL) as AppraisalLayout[]).map((k) => (
            <option key={k} value={k}>{LAYOUT_LABEL[k]}</option>
          ))}
        </Select>
        <div className="space-y-1">
          <label className="block text-xs font-medium text-muted">Chỉ dẫn cho AI (tùy chọn)</label>
          <textarea
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            rows={4}
            maxLength={4000}
            className="w-full px-3 py-2 rounded-lg bg-page border border-line text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/30"
          />
        </div>
        {section && layout !== section.layout && (
          <p className="text-xs text-amber-700">Đổi bố cục có thể làm field SYSTEM hiện có không còn tương thích.</p>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Hủy</Button>
          <Button onClick={submit} loading={loading}>{section ? 'Lưu' : 'Thêm'}</Button>
        </div>
      </div>
    </Modal>
  )
}
