import { useState } from 'react'
import { AlertTriangle, X } from 'lucide-react'
import {
  OVERVIEW_ICON_KEYS,
  type OverviewIconKey,
  type OverviewTemplateSection,
  type SectionStyle,
  type SectionWidth,
} from '@shared/index'
import { Button, ErrorAlert, Input, Select } from '@/components/ui/primitives'
import { describeOverviewError, overviewTemplatesService } from '@/services/overviewTemplatesService'
import { ICON_COMPONENTS, ICON_LABELS, STYLE_LABELS, WIDTH_LABELS } from './overviewIcons'
import { PromptGuide } from './PromptGuide'
import { SectionPreviewCard } from './SectionPreviewCard'

const TITLE_MAX = 200
const PROMPT_MAX = 2000

interface Props {
  templateId: string
  /** Có = sửa, không có = thêm mới */
  section?: OverviewTemplateSection
  onClose: () => void
  onSaved: () => void
}

export function SectionFormModal({ templateId, section, onClose, onSaved }: Props) {
  const [title, setTitle] = useState(section?.title ?? '')
  const [prompt, setPrompt] = useState(section?.prompt ?? '')
  const [width, setWidth] = useState<SectionWidth>(section?.width ?? 'FULL')
  const [style, setStyle] = useState<SectionStyle>(section?.style ?? 'DEFAULT')
  const [icon, setIcon] = useState<string | null>(section?.icon ?? null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const promptChanged = !!section && prompt.trim() !== section.prompt.trim()

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    const t = title.trim()
    const p = prompt.trim()
    if (!t || !p) {
      setError('Vui lòng nhập đầy đủ tiêu đề và câu hỏi cho bot.')
      return
    }
    setError('')
    setLoading(true)
    try {
      if (section) {
        await overviewTemplatesService.updateSection(section.section_id, {
          title: t,
          prompt: p,
          width,
          style,
          icon,
        })
      } else {
        await overviewTemplatesService.addSection(templateId, {
          title: t,
          prompt: p,
          width,
          style,
          icon,
        })
      }
      onSaved()
    } catch (err: unknown) {
      setError(describeOverviewError(err, 'Không thể lưu khối. Vui lòng thử lại.'))
      setLoading(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="w-full max-w-4xl max-h-[92vh] flex flex-col bg-page border border-line rounded-xl shadow-2xl">
        <div className="flex items-center justify-between p-5 border-b border-line bg-surface rounded-t-xl shrink-0">
          <h2 className="text-base font-semibold font-heading text-heading">
            {section ? 'Sửa khối' : 'Thêm khối'}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="text-muted hover:text-heading transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={submit} className="flex-1 overflow-y-auto p-5">
          <div className="grid gap-6 md:grid-cols-[3fr_2fr]">
            <div className="space-y-4">
              {error && <ErrorAlert message={error} />}

              <div>
                <Input
                  label="Tiêu đề khối *"
                  value={title}
                  maxLength={TITLE_MAX}
                  autoFocus
                  placeholder="Ví dụ: Tài sản bảo đảm"
                  onChange={(e) => setTitle(e.target.value)}
                />
                <p className="text-[11px] text-muted mt-1 text-right">
                  {title.length}/{TITLE_MAX}
                </p>
              </div>

              <div className="space-y-1">
                <label className="block text-xs font-medium text-muted">
                  Câu hỏi cho bot *
                </label>
                <textarea
                  value={prompt}
                  rows={7}
                  maxLength={PROMPT_MAX}
                  placeholder="Nội dung bot sẽ trả lời để tổng hợp khối này"
                  onChange={(e) => setPrompt(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-page border border-line text-sm text-heading placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand transition"
                />
                <p className="text-[11px] text-muted text-right">
                  {prompt.length}/{PROMPT_MAX}
                </p>
              </div>

              {promptChanged && (
                <div className="flex gap-2.5 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-800">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>
                    Thay đổi áp dụng cho các lần tổng hợp sau. Hồ sơ cũ giữ nguyên đến khi
                    chuyên viên bấm Cập nhật.
                  </span>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <Select
                  label="Độ rộng"
                  value={width}
                  onChange={(e) => setWidth(e.target.value as SectionWidth)}
                >
                  {(Object.keys(WIDTH_LABELS) as SectionWidth[]).map((w) => (
                    <option key={w} value={w}>
                      {WIDTH_LABELS[w]}
                    </option>
                  ))}
                </Select>
                <Select
                  label="Kiểu hiển thị"
                  value={style}
                  onChange={(e) => setStyle(e.target.value as SectionStyle)}
                >
                  {(Object.keys(STYLE_LABELS) as SectionStyle[]).map((s) => (
                    <option key={s} value={s}>
                      {STYLE_LABELS[s]}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <label className="block text-xs font-medium text-muted">Biểu tượng</label>
                <div className="grid grid-cols-7 gap-1.5">
                  {OVERVIEW_ICON_KEYS.map((key: OverviewIconKey) => {
                    const Icon = ICON_COMPONENTS[key]
                    const selected = icon === key
                    return (
                      <button
                        key={key}
                        type="button"
                        title={ICON_LABELS[key]}
                        aria-pressed={selected}
                        onClick={() => setIcon(selected ? null : key)}
                        className={`h-9 rounded-lg border flex items-center justify-center cursor-pointer transition-colors ${
                          selected
                            ? 'border-brand bg-brand/10 text-brand'
                            : 'border-line text-muted hover:text-heading hover:bg-surface'
                        }`}
                      >
                        <Icon className="w-4 h-4" />
                      </button>
                    )
                  })}
                </div>
                <p className="text-[11px] text-muted">Bấm lại biểu tượng đã chọn để bỏ chọn.</p>
              </div>
            </div>

            <div className="space-y-4">
              <div className="space-y-1.5">
                <div className="text-xs font-medium text-muted">Xem trước</div>
                <SectionPreviewCard title={title} width={width} style={style} icon={icon} />
              </div>
              <PromptGuide />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-5">
            <Button variant="outline" onClick={onClose} disabled={loading}>
              Hủy
            </Button>
            <Button type="submit" loading={loading}>
              {section ? 'Lưu thay đổi' : 'Thêm khối'}
            </Button>
          </div>
        </form>
      </div>
    </div>
  )
}
