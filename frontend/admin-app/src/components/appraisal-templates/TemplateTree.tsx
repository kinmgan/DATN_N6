import { ArrowDown, ArrowUp, Pencil, Plus, Trash2 } from 'lucide-react'
import { Badge, Button } from '@/components/ui/primitives'
import type { FieldOut, PageOut, SectionOut } from '@/services/appraisalTemplatesService'
import { LAYOUT_LABEL, SHOW_CONDITION_LABEL, SOURCE_TYPE_LABEL } from './labels'

interface TreeActions {
  onEditPage: (page: PageOut) => void
  onDeletePage: (page: PageOut) => void
  onMovePage: (page: PageOut, delta: -1 | 1) => void
  onAddSection: (page: PageOut) => void
  onEditSection: (section: SectionOut) => void
  onDeleteSection: (section: SectionOut) => void
  onMoveSection: (page: PageOut, section: SectionOut, delta: -1 | 1) => void
  onAddField: (section: SectionOut) => void
  onEditField: (section: SectionOut, field: FieldOut) => void
  onDeleteField: (field: FieldOut) => void
  onMoveField: (section: SectionOut, field: FieldOut, delta: -1 | 1) => void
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

function Mover({ index, count, onMove }: { index: number; count: number; onMove: (d: -1 | 1) => void }) {
  return (
    <>
      <IconBtn title="Lên" disabled={index === 0} onClick={() => onMove(-1)}><ArrowUp className="w-4 h-4" /></IconBtn>
      <IconBtn title="Xuống" disabled={index === count - 1} onClick={() => onMove(1)}><ArrowDown className="w-4 h-4" /></IconBtn>
    </>
  )
}

function fieldDetail(f: FieldOut): string {
  if (f.source_type === 'SYSTEM') return f.source_key ?? ''
  if (f.source_type === 'FORMULA') return f.formula_key ?? ''
  return f.hint ?? ''
}

export function TemplateTree({ pages, actions }: { pages: PageOut[]; actions: TreeActions }) {
  return (
    <div className="space-y-5">
      {pages.map((page, pi) => (
        <div key={page.page_id} className="rounded-xl border border-line bg-page">
          <div className="flex flex-wrap items-center gap-2 px-4 py-3 bg-surface rounded-t-xl border-b border-line">
            <h3 className="text-sm font-semibold text-heading">{page.title}</h3>
            {page.show_condition && <Badge variant="amber">{SHOW_CONDITION_LABEL[page.show_condition] ?? page.show_condition}</Badge>}
            <div className="ml-auto flex items-center">
              <Mover index={pi} count={pages.length} onMove={(d) => actions.onMovePage(page, d)} />
              <IconBtn title="Sửa trang" onClick={() => actions.onEditPage(page)}><Pencil className="w-4 h-4" /></IconBtn>
              <IconBtn title="Xóa trang" onClick={() => actions.onDeletePage(page)}><Trash2 className="w-4 h-4" /></IconBtn>
            </div>
          </div>

          <div className="p-4 space-y-4">
            {page.sections.map((section, si) => (
              <div key={section.section_id} className="rounded-lg border border-line/80">
                <div className="flex flex-wrap items-center gap-2 px-3 py-2 border-b border-line/70">
                  <span className="text-sm font-medium text-heading">{section.title}</span>
                  <Badge variant="blue">{LAYOUT_LABEL[section.layout]}</Badge>
                  <div className="ml-auto flex items-center">
                    <Mover index={si} count={page.sections.length} onMove={(d) => actions.onMoveSection(page, section, d)} />
                    <IconBtn title="Sửa section" onClick={() => actions.onEditSection(section)}><Pencil className="w-4 h-4" /></IconBtn>
                    <IconBtn title="Xóa section" onClick={() => actions.onDeleteSection(section)}><Trash2 className="w-4 h-4" /></IconBtn>
                  </div>
                </div>
                <ul className="divide-y divide-line/60">
                  {section.fields.map((f, fi) => (
                    <li key={f.field_id} className="flex flex-wrap items-center gap-2 px-3 py-2 text-sm">
                      <span className="font-medium text-heading">{f.name}</span>
                      <code className="text-xs text-muted">{f.code}</code>
                      <Badge variant="zinc">{SOURCE_TYPE_LABEL[f.source_type]}</Badge>
                      <span className="text-xs text-muted">{f.data_type}</span>
                      {fieldDetail(f) && <span className="text-xs text-muted truncate max-w-xs">{fieldDetail(f)}</span>}
                      {f.source_type !== 'COMMENTARY' && (
                        <div className="ml-auto flex items-center">
                          <Mover index={fi} count={section.fields.length} onMove={(d) => actions.onMoveField(section, f, d)} />
                          <IconBtn title="Sửa field" onClick={() => actions.onEditField(section, f)}><Pencil className="w-4 h-4" /></IconBtn>
                          <IconBtn title="Xóa field" onClick={() => actions.onDeleteField(f)}><Trash2 className="w-4 h-4" /></IconBtn>
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
                <div className="px-3 py-2 border-t border-line/70">
                  <Button variant="ghost" onClick={() => actions.onAddField(section)}><Plus className="w-4 h-4" /> Thêm field</Button>
                </div>
              </div>
            ))}
            <Button variant="outline" onClick={() => actions.onAddSection(page)}><Plus className="w-4 h-4" /> Thêm section</Button>
          </div>
        </div>
      ))}
    </div>
  )
}
