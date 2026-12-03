/**
 * Trang chi tiết Mẫu tổng quan – Admin
 * URL: /overview-templates/:templateId
 *
 * Danh sách khối (section) theo thứ tự hiển thị; Thêm / Sửa / Ẩn-Hiện / Xóa / Sắp xếp (nút lên-xuống).
 */

import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  Eye,
  EyeOff,
  Pencil,
  Plus,
  Trash2,
  Zap,
} from 'lucide-react'
import type { OverviewTemplateDetail, OverviewTemplateSection } from '@shared/index'
import { Badge, Button, ErrorAlert, Spinner } from '@/components/ui/primitives'
import { ConfirmModal } from '@/components/overview-templates/ConfirmModal'
import { IconGlyph } from '@/components/overview-templates/IconGlyph'
import { STYLE_LABELS, WIDTH_LABELS } from '@/components/overview-templates/overviewIcons'
import { SectionFormModal } from '@/components/overview-templates/SectionFormModal'
import { TemplateFormModal } from '@/components/overview-templates/TemplateFormModal'
import { Toast } from '@/components/overview-templates/Toast'
import { useToast } from '@/hooks/useToast'
import { describeOverviewError, overviewTemplatesService } from '@/services/overviewTemplatesService'

type DialogState =
  | { type: 'add-section' }
  | { type: 'edit-section'; section: OverviewTemplateSection }
  | { type: 'delete-section'; section: OverviewTemplateSection }
  | { type: 'edit-template' }
  | { type: 'activate' }
  | null

export default function OverviewTemplateDetailPage() {
  const { templateId = '' } = useParams<{ templateId: string }>()
  const [template, setTemplate] = useState<OverviewTemplateDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [fetchError, setFetchError] = useState('')
  const [dialog, setDialog] = useState<DialogState>(null)
  const [busy, setBusy] = useState(false)
  const { toast, showSuccess, showError, dismiss } = useToast()

  const [reloadKey, setReloadKey] = useState(0)
  const load = useCallback(() => setReloadKey((k) => k + 1), [])

  useEffect(() => {
    let cancelled = false
    overviewTemplatesService
      .get(templateId)
      .then((data) => {
        if (cancelled) return
        setTemplate(data)
        setFetchError('')
      })
      .catch((err: unknown) => {
        if (cancelled) return
        setFetchError(describeOverviewError(err, 'Không thể tải mẫu tổng quan. Vui lòng thử lại.'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [templateId, reloadKey])

  const sections = template?.sections ?? []

  const move = async (index: number, delta: -1 | 1) => {
    if (!template) return
    const target = index + delta
    if (target < 0 || target >= sections.length) return
    const reordered = [...sections]
    ;[reordered[index], reordered[target]] = [reordered[target], reordered[index]]
    const previous = template
    setTemplate({ ...template, sections: reordered }) // cập nhật ngay, hoàn tác nếu lỗi
    setBusy(true)
    try {
      const saved = await overviewTemplatesService.reorderSections(
        template.template_id,
        reordered.map((s) => s.section_id),
      )
      setTemplate((cur) => (cur ? { ...cur, sections: saved } : cur))
    } catch (err: unknown) {
      setTemplate(previous)
      showError(describeOverviewError(err, 'Không thể lưu thứ tự khối.'))
    } finally {
      setBusy(false)
    }
  }

  const toggleVisibility = async (section: OverviewTemplateSection) => {
    setBusy(true)
    try {
      await overviewTemplatesService.updateSection(section.section_id, {
        is_active: !section.is_active,
      })
      showSuccess(section.is_active ? 'Đã ẩn khối.' : 'Đã hiện khối.')
      load()
    } catch (err: unknown) {
      showError(describeOverviewError(err, 'Không thể đổi trạng thái hiển thị của khối.'))
    } finally {
      setBusy(false)
    }
  }

  if (loading) {
    return (
      <div className="flex justify-center py-24">
        <Spinner className="w-8 h-8" />
      </div>
    )
  }

  if (!template) {
    return (
      <div className="space-y-4">
        <Link to="/overview-templates" className="inline-flex items-center gap-1.5 text-sm text-brand">
          <ArrowLeft className="w-4 h-4" /> Danh sách mẫu
        </Link>
        <ErrorAlert message={fetchError || 'Không tìm thấy mẫu tổng quan.'} />
      </div>
    )
  }

  const activeCount = sections.filter((s) => s.is_active).length

  return (
    <div className="space-y-6">
      <Toast toast={toast} onClose={dismiss} />

      <Link to="/overview-templates" className="inline-flex items-center gap-1.5 text-sm text-brand">
        <ArrowLeft className="w-4 h-4" /> Danh sách mẫu
      </Link>

      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-2xl font-bold font-heading text-heading leading-none">
              {template.name}
            </h1>
            {template.is_active && <Badge variant="emerald">Đang dùng</Badge>}
          </div>
          <p className="text-sm text-muted mt-1.5">{template.description || 'Chưa có mô tả.'}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <Button variant="outline" onClick={() => setDialog({ type: 'edit-template' })}>
            <Pencil className="w-4 h-4" />
            Sửa thông tin
          </Button>
          {!template.is_active && (
            <Button
              variant="outline"
              disabled={activeCount === 0}
              title={activeCount === 0 ? 'Cần ít nhất một khối đang hiện để kích hoạt' : undefined}
              onClick={() => setDialog({ type: 'activate' })}
            >
              <Zap className="w-4 h-4" />
              Kích hoạt
            </Button>
          )}
          <Button onClick={() => setDialog({ type: 'add-section' })}>
            <Plus className="w-4 h-4" />
            Thêm khối
          </Button>
        </div>
      </div>

      {sections.length === 0 ? (
        <div className="bg-surface border border-line rounded-xl text-center py-12 text-sm text-muted">
          Mẫu chưa có khối nào. Bấm “Thêm khối” để tạo khối đầu tiên.
        </div>
      ) : (
        <ol className="space-y-3">
          {sections.map((s, index) => {
            return (
              <li
                key={s.section_id}
                className={`flex items-start gap-3 bg-surface border border-line rounded-xl p-4 ${
                  s.is_active ? '' : 'opacity-60'
                }`}
              >
                <div className="flex flex-col gap-1 shrink-0">
                  <button
                    type="button"
                    aria-label="Chuyển lên"
                    title="Chuyển lên"
                    disabled={busy || index === 0}
                    onClick={() => void move(index, -1)}
                    className="p-1 rounded border border-line text-muted hover:text-heading disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
                  >
                    <ArrowUp className="w-4 h-4" />
                  </button>
                  <button
                    type="button"
                    aria-label="Chuyển xuống"
                    title="Chuyển xuống"
                    disabled={busy || index === sections.length - 1}
                    onClick={() => void move(index, 1)}
                    className="p-1 rounded border border-line text-muted hover:text-heading disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
                  >
                    <ArrowDown className="w-4 h-4" />
                  </button>
                </div>

                <div className="w-9 h-9 rounded-lg bg-page border border-line text-brand flex items-center justify-center shrink-0">
                  <IconGlyph iconKey={s.icon} className="w-4 h-4" />
                </div>

                <div className="flex-1 min-w-0 space-y-1.5">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs text-muted">#{index + 1}</span>
                    <span className="font-semibold text-heading">{s.title}</span>
                    <Badge variant="blue">{WIDTH_LABELS[s.width]}</Badge>
                    <Badge variant={s.style === 'WARNING' ? 'amber' : 'zinc'}>
                      {STYLE_LABELS[s.style]}
                    </Badge>
                    {!s.is_active && <Badge variant="zinc">Đã ẩn</Badge>}
                  </div>
                  <p className="text-sm text-body line-clamp-2">{s.prompt}</p>
                </div>

                <div className="flex items-center gap-1 shrink-0">
                  <Button
                    variant="ghost"
                    disabled={busy}
                    title={s.is_active ? 'Ẩn khối khỏi trang Tổng quan' : 'Hiện khối'}
                    onClick={() => void toggleVisibility(s)}
                  >
                    {s.is_active ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </Button>
                  <Button
                    variant="ghost"
                    title="Sửa khối"
                    onClick={() => setDialog({ type: 'edit-section', section: s })}
                  >
                    <Pencil className="w-4 h-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    title="Xóa khối"
                    onClick={() => setDialog({ type: 'delete-section', section: s })}
                  >
                    <Trash2 className="w-4 h-4 text-red-600" />
                  </Button>
                </div>
              </li>
            )
          })}
        </ol>
      )}

      {(dialog?.type === 'add-section' || dialog?.type === 'edit-section') && (
        <SectionFormModal
          templateId={template.template_id}
          section={dialog.type === 'edit-section' ? dialog.section : undefined}
          onClose={() => setDialog(null)}
          onSaved={() => {
            const editing = dialog.type === 'edit-section'
            setDialog(null)
            showSuccess(editing ? 'Đã lưu khối.' : 'Đã thêm khối.')
            load()
          }}
        />
      )}

      {dialog?.type === 'edit-template' && (
        <TemplateFormModal
          template={template}
          onClose={() => setDialog(null)}
          onSaved={() => {
            setDialog(null)
            showSuccess('Đã lưu thông tin mẫu.')
            load()
          }}
        />
      )}

      {dialog?.type === 'activate' && (
        <ConfirmModal
          title="Kích hoạt mẫu tổng quan"
          tone="primary"
          confirmLabel="Kích hoạt"
          describeError={(e) => describeOverviewError(e, 'Không thể kích hoạt mẫu.')}
          onClose={() => setDialog(null)}
          onConfirm={async () => {
            await overviewTemplatesService.activate(template.template_id)
            setDialog(null)
            showSuccess('Đã kích hoạt mẫu.')
            load()
          }}
        >
          <p>
            Mẫu <strong className="text-heading">{template.name}</strong> sẽ thay thế mẫu đang dùng
            (nếu có) cho trang Tổng quan của chuyên viên.
          </p>
        </ConfirmModal>
      )}

      {dialog?.type === 'delete-section' && (
        <ConfirmModal
          title="Xác nhận xóa khối"
          confirmLabel="Xóa khối"
          describeError={(e) => describeOverviewError(e, 'Không thể xóa khối.')}
          onClose={() => setDialog(null)}
          onConfirm={async () => {
            await overviewTemplatesService.removeSection(dialog.section.section_id)
            setDialog(null)
            showSuccess('Đã xóa khối.')
            load()
          }}
        >
          <p>
            Bạn sắp xóa khối <strong className="text-heading">{dialog.section.title}</strong>.
          </p>
          <p>
            Khối đã có kết quả tổng quan của hồ sơ sẽ không xóa được; khi đó hãy dùng nút Ẩn.
          </p>
        </ConfirmModal>
      )}
    </div>
  )
}
