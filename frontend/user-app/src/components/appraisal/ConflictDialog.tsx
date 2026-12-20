import type { AppraisalConflict, AppraisalConflictChoice, AppraisalDocNode } from '@shared/index'
import { AlertTriangle } from 'lucide-react'
import { useState } from 'react'
import { formatDateTime, nodeText } from './appraisalUtils'

interface ConflictDialogProps {
  conflicts: AppraisalConflict[]
  currentUserId: string
  saving: boolean
  error: string | null
  onConfirm: (choices: Record<string, AppraisalConflictChoice>) => void
  /** Đóng mà chưa lưu: phần đang soạn vẫn còn trong editor và bản nháp */
  onCancel: () => void
}

interface SideProps {
  name: string
  title: string
  time?: string | null
  node: AppraisalDocNode | null
  checked: boolean
  onSelect: () => void
}

function Side({ name, title, time, node, checked, onSelect }: SideProps) {
  return (
    <label
      className={`block cursor-pointer rounded-lg border p-3 space-y-1.5 ${
        checked ? 'border-brand bg-surface ring-1 ring-brand' : 'border-line bg-surface-elevated hover:bg-surface'
      }`}
    >
      <span className="flex items-center gap-2 text-xs font-semibold text-heading">
        <input type="radio" name={name} checked={checked} onChange={onSelect} />
        {title}
        {time && <span className="font-normal text-muted">{formatDateTime(time)}</span>}
      </span>
      {node === null ? (
        <span className="block text-sm italic text-muted">Đã xóa đoạn này</span>
      ) : (
        <>
          {node.attrs?.hidden === true && <span className="block text-sm italic text-muted">Đã ẩn đoạn này</span>}
          <span className="block max-h-40 overflow-y-auto whitespace-pre-wrap text-sm text-body">
            {nodeText(node) || '(trống)'}
          </span>
        </>
      )}
    </label>
  )
}

/** Người đang lưu chọn bản giữ lại cho từng đoạn mà đồng nghiệp cũng vừa thay đổi. Chưa chọn xong thì chưa lưu gì */
export function ConflictDialog({ conflicts, currentUserId, saving, error, onConfirm, onCancel }: ConflictDialogProps) {
  const [choices, setChoices] = useState<Record<string, AppraisalConflictChoice>>({})
  const remaining = conflicts.filter((c) => !choices[c.block_id]).length
  const choose = (blockId: string, choice: AppraisalConflictChoice) =>
    setChoices((prev) => ({ ...prev, [blockId]: choice }))

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 appraisal-noprint" role="dialog" aria-modal="true" aria-labelledby="conflict-title">
      <div className="flex max-h-full w-full max-w-3xl flex-col rounded-2xl border border-line bg-surface-elevated shadow-xl">
        <div className="space-y-1 border-b border-line p-5">
          <h2 id="conflict-title" className="flex items-center gap-2 text-base font-semibold text-heading">
            <AlertTriangle className="h-4 w-4 text-amber-600" /> Có {conflicts.length} đoạn cũng vừa được thay đổi ở nơi khác
          </h2>
          <p className="text-xs text-muted">
            Trang chưa được lưu. Chọn bản giữ lại cho từng đoạn. Nếu chọn bản của người khác, phần bạn sửa ở đoạn đó sẽ mất.
          </p>
        </div>

        <div className="space-y-5 overflow-y-auto p-5">
          {conflicts.map((c) => {
            const mineAgain = c.theirs_user_id === currentUserId
            const sameText =
              c.theirs !== null && nodeText(c.mine) === nodeText(c.theirs) && c.mine.attrs?.hidden === c.theirs.attrs?.hidden
            return (
              <div key={c.block_id} className="space-y-1.5">
                <div className="grid gap-2 md:grid-cols-2">
                  <Side
                    name={c.block_id}
                    title="Bản bạn đang soạn"
                    node={c.mine}
                    checked={choices[c.block_id] === 'MINE'}
                    onSelect={() => choose(c.block_id, 'MINE')}
                  />
                  <Side
                    name={c.block_id}
                    title={mineAgain ? 'Bản bạn đã lưu ở nơi khác' : `Bản của ${c.theirs_user_name ?? 'chuyên viên khác'}`}
                    time={c.theirs_at}
                    node={c.theirs}
                    checked={choices[c.block_id] === 'THEIRS'}
                    onSelect={() => choose(c.block_id, 'THEIRS')}
                  />
                </div>
                {sameText && <p className="text-xs text-muted">Hai bản giống nhau về chữ, chỉ khác định dạng.</p>}
              </div>
            )
          })}
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2 border-t border-line p-5">
          <span role="status" className={`mr-auto text-xs ${error ? 'text-red-600' : 'text-muted'}`}>
            {error ?? (remaining > 0 ? `Còn ${remaining} đoạn chưa chọn` : '')}
          </span>
          <button type="button" disabled={saving} onClick={onCancel} className="rounded-lg border border-line px-3.5 py-1.5 text-sm text-heading hover:bg-surface disabled:opacity-50 cursor-pointer">
            Để sau, soạn tiếp
          </button>
          <button
            type="button"
            disabled={remaining > 0 || saving}
            onClick={() => onConfirm(choices)}
            className="rounded-lg bg-brand px-3.5 py-1.5 text-sm font-medium text-brand-foreground hover:bg-brand-hover disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          >
            {saving ? 'Đang lưu...' : 'Lưu với lựa chọn này'}
          </button>
        </div>
      </div>
    </div>
  )
}
