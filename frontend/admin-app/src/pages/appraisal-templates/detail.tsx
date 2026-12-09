/**
 * Trang chi tiết template thẩm định – Admin (cây trang → section → field)
 * URL: /appraisal-templates/:templateId
 */

import { ArrowLeft, CheckCircle2, Plus } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { FieldFormModal } from '@/components/appraisal-templates/FieldFormModal'
import { PageFormModal } from '@/components/appraisal-templates/PageFormModal'
import { SectionFormModal } from '@/components/appraisal-templates/SectionFormModal'
import { TemplateTree } from '@/components/appraisal-templates/TemplateTree'
import { Badge, Button, EmptyState, ErrorAlert, Spinner } from '@/components/ui/primitives'
import {
  type AppraisalCatalog,
  appraisalTemplatesService,
  type FieldOut,
  getErrorMessage,
  type PageOut,
  type SectionOut,
  type TemplateDetailOut,
} from '@/services/appraisalTemplatesService'

type Dialog =
  | { type: 'page'; page?: PageOut }
  | { type: 'section'; pageId: string; section?: SectionOut }
  | { type: 'field'; section: SectionOut; field?: FieldOut }
  | null

function moved<T>(items: T[], index: number, delta: -1 | 1): T[] {
  const next = [...items]
  const target = index + delta
  if (target < 0 || target >= next.length) return next
  ;[next[index], next[target]] = [next[target], next[index]]
  return next
}

export default function AppraisalTemplateDetailPage() {
  const { templateId } = useParams<{ templateId: string }>()
  const [template, setTemplate] = useState<TemplateDetailOut | null>(null)
  const [catalog, setCatalog] = useState<AppraisalCatalog | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [dialog, setDialog] = useState<Dialog>(null)

  const [reloadKey, setReloadKey] = useState(0)
  const load = useCallback(async () => setReloadKey((k) => k + 1), [])

  useEffect(() => {
    if (!templateId) return
    let alive = true
    Promise.all([appraisalTemplatesService.get(templateId), appraisalTemplatesService.catalog()])
      .then(([detail, cat]) => {
        if (!alive) return
        setTemplate(detail)
        setCatalog(cat)
      })
      .catch((err) => alive && setError(getErrorMessage(err)))
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [templateId, reloadKey])

  const run = async (action: () => Promise<unknown>) => {
    setError('')
    try {
      await action()
      await load()
    } catch (err) {
      setError(getErrorMessage(err))
    }
  }

  const done = () => {
    setDialog(null)
    void load()
  }

  if (loading) return <div className="flex justify-center py-12"><Spinner /></div>
  if (!template || !catalog) return <ErrorAlert message={error || 'Không tải được template.'} />

  const confirm = (message: string, action: () => Promise<unknown>) => {
    if (window.confirm(message)) void run(action)
  }

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <Link to="/appraisal-templates" className="inline-flex items-center gap-1 text-xs text-muted hover:text-heading">
          <ArrowLeft className="w-3.5 h-3.5" /> Danh sách template
        </Link>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold font-heading text-heading">{template.name}</h1>
            {template.is_active ? <Badge variant="emerald">Đang kích hoạt</Badge> : <Badge>Chưa kích hoạt</Badge>}
          </div>
          <div className="flex gap-2">
            {!template.is_active && (
              <Button
                variant="outline"
                onClick={() => confirm(`Kích hoạt “${template.name}”?`, () => appraisalTemplatesService.activate(template.template_id))}
              >
                <CheckCircle2 className="w-4 h-4" /> Kích hoạt
              </Button>
            )}
            <Button onClick={() => setDialog({ type: 'page' })}><Plus className="w-4 h-4" /> Thêm trang</Button>
          </div>
        </div>
        {template.is_active && (
          <p className="text-xs text-muted">
            Template đang kích hoạt: thay đổi áp dụng cho hồ sơ mới; hồ sơ đã có trang hiện nhãn “Template đã đổi” ở section bị ảnh hưởng.
          </p>
        )}
      </div>

      {error && <ErrorAlert message={error} />}

      {template.pages.length === 0 ? (
        <EmptyState message="Template chưa có trang nào." />
      ) : (
        <TemplateTree
          pages={template.pages}
          actions={{
            onEditPage: (page) => setDialog({ type: 'page', page }),
            onDeletePage: (page) =>
              confirm(`Xóa trang “${page.title}” cùng các section và field?`, () => appraisalTemplatesService.deletePage(page.page_id)),
            onMovePage: (page, delta) => {
              const i = template.pages.findIndex((p) => p.page_id === page.page_id)
              void run(() => appraisalTemplatesService.reorderPages(template.template_id, moved(template.pages, i, delta).map((p) => p.page_id)))
            },
            onAddSection: (page) => setDialog({ type: 'section', pageId: page.page_id }),
            onEditSection: (section) => setDialog({ type: 'section', pageId: section.page_id, section }),
            onDeleteSection: (section) =>
              confirm(`Xóa section “${section.title}”?`, () => appraisalTemplatesService.deleteSection(section.section_id)),
            onMoveSection: (page, section, delta) => {
              const i = page.sections.findIndex((s) => s.section_id === section.section_id)
              void run(() => appraisalTemplatesService.reorderSections(page.page_id, moved(page.sections, i, delta).map((s) => s.section_id)))
            },
            onAddField: (section) => setDialog({ type: 'field', section }),
            onEditField: (section, field) => setDialog({ type: 'field', section, field }),
            onDeleteField: (field) =>
              confirm(`Xóa field “${field.name}”?`, () => appraisalTemplatesService.deleteField(field.field_id)),
            onMoveField: (section, field, delta) => {
              const i = section.fields.findIndex((f) => f.field_id === field.field_id)
              void run(() => appraisalTemplatesService.reorderFields(section.section_id, moved(section.fields, i, delta).map((f) => f.field_id)))
            },
          }}
        />
      )}

      {dialog?.type === 'page' && (
        <PageFormModal templateId={template.template_id} page={dialog.page} onClose={() => setDialog(null)} onDone={done} />
      )}
      {dialog?.type === 'section' && (
        <SectionFormModal pageId={dialog.pageId} section={dialog.section} onClose={() => setDialog(null)} onDone={done} />
      )}
      {dialog?.type === 'field' && (
        <FieldFormModal section={dialog.section} field={dialog.field} catalog={catalog} onClose={() => setDialog(null)} onDone={done} />
      )}
    </div>
  )
}
