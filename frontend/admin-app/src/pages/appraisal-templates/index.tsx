/**
 * Trang Quản lý template thẩm định – Admin
 * URL: /appraisal-templates
 */

import { CheckCircle2, Copy, Pencil, Plus, Trash2 } from 'lucide-react'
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
    if (!window.confirm(`Kích hoạt “${t.name}”? Template đang kích hoạt sẽ được tắt; các hồ sơ đã có trang giữ nguyên nội dung.`)) return
    void run(() => appraisalTemplatesService.activate(t.template_id))
  }
  const remove = (t: TemplateOut) => {
    if (!window.confirm(`Xóa template “${t.name}”?`)) return
    void run(() => appraisalTemplatesService.remove(t.template_id))
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold font-heading text-heading">Template thẩm định</h1>
          <p className="text-sm text-muted">Cấu trúc trang, section và field AI lập cho từng hồ sơ. Chỉ một template được kích hoạt.</p>
        </div>
        <Button onClick={() => setDialog({ type: 'create' })}><Plus className="w-4 h-4" /> Tạo template</Button>
      </div>

      {error && <ErrorAlert message={error} />}

      {loading ? (
        <div className="flex justify-center py-12"><Spinner /></div>
      ) : templates.length === 0 ? (
        <EmptyState message="Chưa có template nào." />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full text-sm">
            <thead className="bg-surface text-left text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="px-4 py-3">Tên</th>
                <th className="px-4 py-3">Trạng thái</th>
                <th className="px-4 py-3 text-right">Trang</th>
                <th className="px-4 py-3 text-right">Section</th>
                <th className="px-4 py-3">Cập nhật</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-line/70">
              {templates.map((t) => (
                <tr key={t.template_id}>
                  <td className="px-4 py-3">
                    <Link to={`/appraisal-templates/${t.template_id}`} className="font-medium text-heading hover:underline">{t.name}</Link>
                    {t.description && <p className="text-xs text-muted">{t.description}</p>}
                  </td>
                  <td className="px-4 py-3">{t.is_active ? <Badge variant="emerald">Đang kích hoạt</Badge> : <Badge>Chưa kích hoạt</Badge>}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{t.page_count}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{t.section_count}</td>
                  <td className="px-4 py-3 text-muted">{new Date(t.updated_at).toLocaleString('vi-VN', { hour12: false })}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1">
                      {!t.is_active && (
                        <Button variant="outline" onClick={() => activate(t)} title="Kích hoạt"><CheckCircle2 className="w-4 h-4" /> Kích hoạt</Button>
                      )}
                      <Button variant="ghost" onClick={() => setDialog({ type: 'edit', template: t })} title="Sửa tên và mô tả"><Pencil className="w-4 h-4" /></Button>
                      <Button variant="ghost" onClick={() => void clone(t)} title="Nhân bản"><Copy className="w-4 h-4" /></Button>
                      {!t.is_active && <Button variant="ghost" onClick={() => remove(t)} title="Xóa"><Trash2 className="w-4 h-4" /></Button>}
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
