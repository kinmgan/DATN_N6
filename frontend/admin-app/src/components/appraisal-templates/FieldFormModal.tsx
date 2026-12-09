import { useMemo, useState } from 'react'
import { Button, ErrorAlert, Input, Modal, Select } from '@/components/ui/primitives'
import {
  type AppraisalCatalog,
  type AppraisalDataType,
  type AppraisalSourceType,
  appraisalTemplatesService,
  type FieldInput,
  type FieldOut,
  getErrorMessage,
  type SectionOut,
} from '@/services/appraisalTemplatesService'
import { SOURCE_TYPE_LABEL } from './labels'

interface Props {
  section: SectionOut
  field?: FieldOut
  catalog: AppraisalCatalog
  onClose: () => void
  onDone: () => void
}

const EDITABLE_TYPES: AppraisalSourceType[] = ['EXTRACT', 'SYSTEM', 'FORMULA']

export function FieldFormModal({ section, field, catalog, onClose, onDone }: Props) {
  const [sourceType, setSourceType] = useState<AppraisalSourceType>(field?.source_type ?? 'EXTRACT')
  const [code, setCode] = useState(field?.code ?? '')
  const [name, setName] = useState(field?.name ?? '')
  const [dataType, setDataType] = useState<AppraisalDataType>(field?.data_type ?? 'TEXT')
  const [hint, setHint] = useState(field?.hint ?? '')
  const [options, setOptions] = useState((field?.options ?? []).join('\n'))
  const [sourceKey, setSourceKey] = useState(field?.source_key ?? '')
  const [formulaKey, setFormulaKey] = useState(field?.formula_key ?? '')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Chỉ gợi ý nguồn có cùng bố cục với section (backend cũng kiểm tra)
  const sources = useMemo(
    () => catalog.source_keys.filter((s) => s.layout === section.layout),
    [catalog, section.layout],
  )

  const pickSource = (key: string) => {
    setSourceKey(key)
    const spec = catalog.source_keys.find((s) => s.key === key)
    if (spec) setDataType(spec.data_type)
  }
  const pickFormula = (key: string) => {
    setFormulaKey(key)
    const spec = catalog.formula_keys.find((f) => f.key === key)
    if (spec) setDataType(spec.data_type)
  }

  const submit = async () => {
    if (!code.trim() || !name.trim()) {
      setError('Vui lòng nhập mã và tên field.')
      return
    }
    if (sourceType === 'SYSTEM' && !sourceKey) return setError('Chọn nguồn hệ thống.')
    if (sourceType === 'FORMULA' && !formulaKey) return setError('Chọn công thức.')
    const optionList = options.split('\n').map((o) => o.trim()).filter(Boolean)
    const body: FieldInput = {
      code: code.trim(),
      name: name.trim(),
      source_type: sourceType,
      data_type: dataType,
      options: dataType === 'CHOICE' ? optionList : null,
      hint: sourceType === 'EXTRACT' ? hint.trim() || null : null,
      source_key: sourceType === 'SYSTEM' ? sourceKey : null,
      formula_key: sourceType === 'FORMULA' ? formulaKey : null,
    }
    setLoading(true)
    setError('')
    try {
      if (field) await appraisalTemplatesService.updateField(field.field_id, body)
      else await appraisalTemplatesService.createField(section.section_id, body)
      onDone()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const typeLocked = sourceType === 'SYSTEM' || sourceType === 'FORMULA'
  const formula = catalog.formula_keys.find((f) => f.key === formulaKey)

  return (
    <Modal title={field ? 'Sửa field' : `Thêm field vào “${section.title}”`} onClose={onClose}>
      <div className="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
        {error && <ErrorAlert message={error} />}
        <Select label="Loại field" value={sourceType} onChange={(e) => setSourceType(e.target.value as AppraisalSourceType)}>
          {EDITABLE_TYPES.map((t) => (
            <option key={t} value={t}>{SOURCE_TYPE_LABEL[t]}</option>
          ))}
        </Select>
        <Input label="Mã (chữ thường, số, gạch dưới)" value={code} onChange={(e) => setCode(e.target.value)} placeholder="vd: doanh_thu" />
        <Input label="Tên hiển thị" value={name} onChange={(e) => setName(e.target.value)} maxLength={200} />

        {sourceType === 'SYSTEM' && (
          <Select label={`Nguồn hệ thống (bố cục ${section.layout})`} value={sourceKey} onChange={(e) => pickSource(e.target.value)}>
            <option value="">-- Chọn nguồn --</option>
            {sources.map((s) => (
              <option key={s.key} value={s.key}>{s.group} · {s.label}</option>
            ))}
          </Select>
        )}
        {sourceType === 'FORMULA' && (
          <>
            <Select label="Công thức" value={formulaKey} onChange={(e) => pickFormula(e.target.value)}>
              <option value="">-- Chọn công thức --</option>
              {catalog.formula_keys.map((f) => (
                <option key={f.key} value={f.key}>{f.label}</option>
              ))}
            </Select>
            {formula && (
              <p className="text-xs text-muted">
                {formula.expression}. Cần các field mã: {formula.source_field_codes.join(', ')}
                {formula.requires_previous_period ? ' (cần kỳ trước)' : ''}.
              </p>
            )}
          </>
        )}

        <Select
          label="Kiểu dữ liệu"
          value={dataType}
          disabled={typeLocked}
          onChange={(e) => setDataType(e.target.value as AppraisalDataType)}
        >
          {catalog.data_types.map((d) => (
            <option key={d.key} value={d.key}>{d.label}</option>
          ))}
        </Select>
        {dataType === 'CHOICE' && (
          <div className="space-y-1">
            <label className="block text-xs font-medium text-muted">Các lựa chọn (mỗi dòng một giá trị)</label>
            <textarea value={options} onChange={(e) => setOptions(e.target.value)} rows={4}
              className="w-full px-3 py-2 rounded-lg bg-page border border-line text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/30" />
          </div>
        )}
        {sourceType === 'EXTRACT' && (
          <Input label="Gợi ý bóc tách cho AI (tùy chọn)" value={hint} onChange={(e) => setHint(e.target.value)} maxLength={1000} />
        )}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Hủy</Button>
          <Button onClick={submit} loading={loading}>{field ? 'Lưu' : 'Thêm'}</Button>
        </div>
      </div>
    </Modal>
  )
}
