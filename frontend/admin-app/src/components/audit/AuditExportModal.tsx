/**
 * AuditExportModal — chọn khoảng thời gian (giữ các bộ lọc khác) rồi xuất Excel.
 */

import { useState } from 'react'
import { FileSpreadsheet } from 'lucide-react'
import { Button, Modal } from '@/components/ui/primitives'

interface Props {
  initialSince?: string
  initialUntil?: string
  exporting: boolean
  onClose: () => void
  onExport: (since: string, until: string) => void
}

function isoDate(d: Date): string {
  return d.toISOString().slice(0, 10)
}

function daysAgo(n: number): string {
  const d = new Date()
  d.setDate(d.getDate() - n)
  return isoDate(d)
}

const QUICK: { label: string; days: number }[] = [
  { label: 'Hôm nay', days: 0 },
  { label: '7 ngày', days: 6 },
  { label: '30 ngày', days: 29 },
  { label: '90 ngày', days: 89 },
]

export function AuditExportModal({ initialSince, initialUntil, exporting, onClose, onExport }: Props) {
  const [since, setSince] = useState(initialSince?.slice(0, 10) ?? daysAgo(6))
  const [until, setUntil] = useState(initialUntil?.slice(0, 10) ?? isoDate(new Date()))

  const invalid = !since || !until || since > until
  const inputCls =
    'w-full px-3 py-2 rounded-md bg-page border border-line text-sm text-heading focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand transition'

  return (
    <Modal title="Xuất nhật ký kiểm toán" onClose={onClose}>
      <div className="space-y-4">
        <div className="flex gap-1.5 flex-wrap">
          {QUICK.map((q) => (
            <button
              key={q.label}
              type="button"
              onClick={() => {
                setSince(daysAgo(q.days))
                setUntil(isoDate(new Date()))
              }}
              className="px-2.5 py-1 rounded-md text-xs font-medium border border-line bg-page text-body hover:bg-surface transition cursor-pointer"
            >
              {q.label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-2 gap-3">
          <label className="space-y-1 block">
            <span className="text-xs font-medium text-muted">Từ ngày</span>
            <input
              type="date"
              value={since}
              max={until || undefined}
              onChange={(e) => setSince(e.target.value)}
              className={inputCls}
            />
          </label>
          <label className="space-y-1 block">
            <span className="text-xs font-medium text-muted">Đến ngày</span>
            <input
              type="date"
              value={until}
              min={since || undefined}
              onChange={(e) => setUntil(e.target.value)}
              className={inputCls}
            />
          </label>
        </div>

        {invalid && since && until && (
          <p className="text-xs text-red-600">&quot;Từ ngày&quot; phải nhỏ hơn hoặc bằng &quot;Đến ngày&quot;.</p>
        )}

        <p className="text-xs text-muted">
          File Excel (.xlsx) áp dụng khoảng thời gian trên cùng các bộ lọc đang chọn (hệ thống, người thực hiện,
          trạng thái...). Tối đa 10.000 dòng.
        </p>

        <div className="flex justify-end gap-2 pt-1">
          <Button variant="outline" onClick={onClose} disabled={exporting}>
            Hủy
          </Button>
          <Button onClick={() => onExport(since, until)} loading={exporting} disabled={invalid}>
            <FileSpreadsheet className="w-4 h-4" />
            Xuất Excel
          </Button>
        </div>
      </div>
    </Modal>
  )
}
