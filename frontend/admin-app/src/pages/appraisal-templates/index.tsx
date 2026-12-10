/**
 * Trang Quản lý template thẩm định – Admin
 * URL: /appraisal-templates
 */

import { ArrowRight, Copy, Pencil, Plus, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { TemplateFormModal } from '@/components/appraisal-templates/TemplateFormModal'
import { Badge, Button, EmptyState, ErrorAlert, Spinner } from '@/components/ui/primitives'
import { appraisalTemplatesService, getErrorMessage, type TemplateOut } from '@/services/appraisalTemplatesService'

export default function AppraisalTemplatesPage() {
  const [templates, setTemplates] = useState<TemplateOut[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [dialog, setDialog] = useState<{ type: 'create' } | { type: 'edit'; template: TemplateOut } | null>(null)

  const [reloadKey, setReloadKey] = useState(0)
  const load = useCallback(async () => setReloadKey((k) => k + 1), [])

  useEffect(() => {
    let alive = true
    appraisalTemplatesService
      .list()
      .then((items) => alive && setTemplates(items))
      .catch((err) => alive && setError(getErrorMessage(err)))
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [reloadKey])

  const run = async (action: () => Promise<unknown>) => {
    setError('')
    try {
      await action()
      await load()
    } catch (err) {
      setError(getErrorMessage(err))
    }
  }

  const clone = (t: TemplateOut) =>
    run(() => appraisalTemplatesService.create({ name: `${t.name} (bản sao)`, description: t.description, clone_from: t.template_id }))
  const activate = (t: TemplateOut) => {
    if (!window.confirm(`Áp dụng “${t.name}”? Mẫu đang áp dụng hiện tại sẽ chuyển về Bản lưu; các hồ sơ đã có trang giữ nguyên nội dung.`)) return
    void run(() => appraisalTemplatesService.activate(t.template_id))
  }
  const remove = (t: TemplateOut) => {
    if (!window.confirm(`Xóa template “${t.name}”?`)) return
    void run(() => appraisalTemplatesService.remove(t.template_id))
  }

  const activeTemplate = templates.find((t) => t.is_active)

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-[22px] font-semibold font-heading text-heading tracking-tight">
          Template thẩm định
        </h1>
        <Button onClick={() => setDialog({ type: 'create' })}>
          <Plus className="w-4 h-4" /> Tạo template
        </Button>
      </div>

      {/* Thẻ tiêu điểm: Template đang áp dụng */}
      {!loading && templates.length > 0 && (
        activeTemplate ? (
          <div className="rounded-2xl bg-surface-elevated border border-[#cde0da] px-6 py-4 shadow-[0_3px_14px_rgba(15,45,59,0.045)] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1 min-w-0">
              <div className="flex items-center gap-2.5 flex-wrap">
                <Badge variant="emerald">Đang áp dụng</Badge>
                <span className="text-xs text-muted">
                  {activeTemplate.page_count} trang · {activeTemplate.section_count} section
                </span>
              </div>
              <Link
                to={`/appraisal-templates/${activeTemplate.template_id}`}
                className="block text-base font-semibold font-heading text-heading hover:text-brand transition-colors truncate pt-0.5"
              >
                {activeTemplate.name}
              </Link>
              {activeTemplate.description && (
                <p className="text-xs text-muted line-clamp-1">{activeTemplate.description}</p>
              )}
            </div>

            <Link
              to={`/appraisal-templates/${activeTemplate.template_id}`}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#eef5f3] text-xs font-semibold text-heading hover:bg-[#dfece8] transition-colors shrink-0"
            >
              Mở cấu hình <ArrowRight className="w-3.5 h-3.5 text-brand" />
            </Link>
          </div>
        ) : (
          <div className="rounded-2xl bg-[#fffbeb] border border-[#fde68a] px-4 py-3 text-xs text-[#b45309] font-medium">
            Chưa có template nào được áp dụng. Vui lòng chọn &ldquo;Áp dụng&rdquo; một mẫu bên dưới.
          </div>
        )
      )}

      {error && <ErrorAlert message={error} />}

      {loading ? (
        <div className="flex justify-center py-12"><Spinner /></div>
      ) : templates.length === 0 ? (
        <div className="editorial-panel">
          <EmptyState message="Chưa có template nào." />
        </div>
      ) : (
        <div className="editorial-panel overflow-x-auto">
          <table className="editorial-table text-left">
            <thead>
              <tr>
                <th>Tên mẫu thẩm định</th>
                <th>Trạng thái</th>
                <th className="text-right">Số trang</th>
                <th className="text-right">Section</th>
                <th>Cập nhật</th>
                <th className="text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {templates.map((t) => (
                <tr key={t.template_id}>
                  <td>
                    <Link to={`/appraisal-templates/${t.template_id}`} className="font-medium text-heading hover:text-brand transition-colors">
                      {t.name}
                    </Link>
                    {t.description && <p className="text-xs text-muted mt-0.5">{t.description}</p>}
                  </td>
                  <td className="whitespace-nowrap">
                    {t.is_active ? <Badge variant="emerald">Đang áp dụng</Badge> : <Badge>Bản lưu</Badge>}
                  </td>
                  <td className="text-right text-heading tabular-nums">{t.page_count}</td>
                  <td className="text-right text-heading tabular-nums">{t.section_count}</td>
                  <td className="text-xs text-muted whitespace-nowrap tabular-nums">
                    {new Date(t.updated_at).toLocaleString('vi-VN', { hour12: false })}
                  </td>
                  <td>
                    <div className="flex items-center justify-end gap-1">
                      {!t.is_active && (
                        <Button
                          variant="outline"
                          onClick={() => activate(t)}
                          title="Áp dụng mẫu này cho các hồ sơ mới"
                          className="!rounded-lg text-xs py-1.5 px-3 font-semibold text-brand border-brand/30 hover:bg-[#eef5f3] hover:border-brand/50 mr-1"
                        >
                          Áp dụng
                        </Button>
                      )}
                      <Button variant="ghost" onClick={() => setDialog({ type: 'edit', template: t })} title="Sửa tên và mô tả" className="px-2.5"><Pencil className="w-4 h-4" /></Button>
                      <Button variant="ghost" onClick={() => void clone(t)} title="Nhân bản" className="px-2.5"><Copy className="w-4 h-4" /></Button>
                      {!t.is_active && <Button variant="ghost" onClick={() => remove(t)} title="Xóa" className="px-2.5 hover:text-rose-600 hover:bg-rose-50"><Trash2 className="w-4 h-4" /></Button>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {dialog && (
        <TemplateFormModal
          template={dialog.type === 'edit' ? dialog.template : undefined}
          templates={templates}
          onClose={() => setDialog(null)}
          onDone={() => {
            setDialog(null)
            void load()
          }}
        />
      )}
    </div>
  )
}
