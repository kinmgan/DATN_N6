import { Pencil, Plus, Trash2 } from 'lucide-react'
import { Badge, Button } from '@/components/ui/primitives'
import type { FieldOut, PageOut, SectionOut } from '@/services/appraisalTemplatesService'
import { DragList } from './DragList'
import { LAYOUT_LABEL, SHOW_CONDITION_LABEL, SOURCE_TYPE_LABEL } from './labels'

interface TreeActions {
  onEditPage: (page: PageOut) => void
  onDeletePage: (page: PageOut) => void
  onReorderPages: (ids: string[]) => void
  onAddSection: (page: PageOut) => void
  onEditSection: (section: SectionOut) => void
  onDeleteSection: (section: SectionOut) => void
  onReorderSections: (page: PageOut, ids: string[]) => void
  onAddField: (section: SectionOut) => void
  onEditField: (section: SectionOut, field: FieldOut) => void
  onDeleteField: (field: FieldOut) => void
  onReorderFields: (section: SectionOut, ids: string[]) => void
}

function IconBtn({ title, onClick, disabled, children }: { title: string; onClick: () => void; disabled?: boolean; children: React.ReactNode }) {
  return (
    <button
      type="button"
      title={title}
      aria-label={title}
      onClick={onClick}
      disabled={disabled}
      className="p-1.5 rounded-md text-muted hover:text-heading hover:bg-surface disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
    >
      {children}
    </button>
  )
}

function fieldDetail(f: FieldOut): string {
  if (f.source_type === 'SYSTEM') return f.source_key ?? ''
  if (f.source_type === 'FORMULA') return f.formula_key ?? ''
  return f.hint ?? ''
}

export function TemplateTree({ pages, actions }: { pages: PageOut[]; actions: TreeActions }) {
  return (
    <DragList
      className="space-y-5"
      items={pages}
      getId={(p) => p.page_id}
      onReorder={actions.onReorderPages}
      itemClassName="rounded-xl border border-line bg-page"
      renderItem={(page, pageHandle) => (
        <>
          <div className="flex flex-wrap items-center gap-2 px-3 py-3 bg-surface rounded-t-xl border-b border-line">
            {pageHandle}
            <h3 className="text-sm font-semibold text-heading">{page.title}</h3>
            {page.show_condition && <Badge variant="amber">{SHOW_CONDITION_LABEL[page.show_condition] ?? page.show_condition}</Badge>}
            <div className="ml-auto flex items-center">
              <IconBtn title="Sửa trang" onClick={() => actions.onEditPage(page)}><Pencil className="w-4 h-4" /></IconBtn>
              <IconBtn title="Xóa trang" onClick={() => actions.onDeletePage(page)}><Trash2 className="w-4 h-4" /></IconBtn>
            </div>
          </div>

          <div className="p-4 space-y-4">
            <DragList
              className="space-y-4"
              items={page.sections}
              getId={(s) => s.section_id}
              onReorder={(ids) => actions.onReorderSections(page, ids)}
              itemClassName="rounded-lg border border-line/80"
              renderItem={(section, sectionHandle) => (
                <>
                  <div className="flex flex-wrap items-center gap-2 px-2 py-2 border-b border-line/70">
                    {sectionHandle}
                    <span className="text-sm font-medium text-heading">{section.title}</span>
                    <Badge variant="blue">{LAYOUT_LABEL[section.layout]}</Badge>
                    <div className="ml-auto flex items-center">
                      <IconBtn title="Sửa section" onClick={() => actions.onEditSection(section)}><Pencil className="w-4 h-4" /></IconBtn>
                      <IconBtn title="Xóa section" onClick={() => actions.onDeleteSection(section)}><Trash2 className="w-4 h-4" /></IconBtn>
                    </div>
                  </div>
                  <DragList
                    className="divide-y divide-line/60"
                    items={section.fields}
                    getId={(f) => f.field_id}
                    onReorder={(ids) => actions.onReorderFields(section, ids)}
                    isLocked={(f) => f.source_type === 'COMMENTARY'}
                    itemClassName="px-2 py-2 text-sm"
                    renderItem={(f, fieldHandle) => (
                      <div className="flex flex-wrap items-center gap-2">
                        {fieldHandle ?? <span className="w-6" />}
                        <span className="font-medium text-heading">{f.name}</span>
                        <code className="text-xs text-muted">{f.code}</code>
                        <Badge variant="zinc">{SOURCE_TYPE_LABEL[f.source_type]}</Badge>
                        <span className="text-xs text-muted">{f.data_type}</span>
                        {fieldDetail(f) && <span className="text-xs text-muted truncate max-w-xs">{fieldDetail(f)}</span>}
                        {f.source_type !== 'COMMENTARY' && (
                          <div className="ml-auto flex items-center">
                            <IconBtn title="Sửa field" onClick={() => actions.onEditField(section, f)}><Pencil className="w-4 h-4" /></IconBtn>
                            <IconBtn title="Xóa field" onClick={() => actions.onDeleteField(f)}><Trash2 className="w-4 h-4" /></IconBtn>
                          </div>
                        )}
                      </div>
                    )}
                  />
                  <div className="px-3 py-2 border-t border-line/70">
                    <Button variant="ghost" onClick={() => actions.onAddField(section)}><Plus className="w-4 h-4" /> Thêm field</Button>
                  </div>
                </>
              )}
            />
            <Button variant="outline" onClick={() => actions.onAddSection(page)}><Plus className="w-4 h-4" /> Thêm section</Button>
          </div>
        </>
      )}
    />
  )
}
