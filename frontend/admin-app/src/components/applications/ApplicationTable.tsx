import type { CreditApplicationListItem } from '@/services/applicationsService'

export function formatCurrencyShort(amount: number | string): string {
  const num = typeof amount === 'string' ? parseFloat(amount) : amount
  if (isNaN(num)) return String(amount)
  if (num >= 1_000_000_000) {
    const b = (num / 1_000_000_000).toFixed(num % 1_000_000_000 === 0 ? 0 : 1)
    return `${b}B`
  }
  if (num >= 1_000_000) {
    const m = (num / 1_000_000).toFixed(num % 1_000_000 === 0 ? 0 : 1)
    return `${m}M`
  }
  return new Intl.NumberFormat('vi-VN').format(num)
}

export function formatCurrencyFull(amount: number | string, currency = 'VND'): string {
  const num = typeof amount === 'string' ? parseFloat(amount) : amount
  if (isNaN(num)) return `${amount} ${currency}`
  return `${new Intl.NumberFormat('vi-VN').format(num)} ${currency}`
}

interface ApplicationTableProps {
  items: CreditApplicationListItem[]
  offset: number
  onSelect: (item: CreditApplicationListItem) => void
  onClose: (item: CreditApplicationListItem) => void
}

export function ApplicationTable({
  items,
  offset,
  onSelect,
  onClose,
}: ApplicationTableProps) {
  return (
    <div className="overflow-x-auto rounded-xl border border-line bg-page shadow-2xs">
      <table className="w-full text-left text-sm border-collapse">
        {/* Table Header matching sketch */}
        <thead className="bg-surface text-heading font-semibold border-b border-line">
          <tr>
            <th className="py-3.5 px-4 text-center w-16 border-r border-line">STT</th>
            <th className="py-3.5 px-5 text-center w-36 border-r border-line">App_id</th>
            <th className="py-3.5 px-5 border-r border-line">Tên cty</th>
            <th className="py-3.5 px-5 text-center w-36 border-r border-line">Số tiền vay</th>
            <th className="py-3.5 px-5 text-center w-36 border-r border-line">Trạng thái</th>
            <th className="py-3.5 px-5 text-center w-48">Thao tác</th>
          </tr>
        </thead>

        {/* Table Body */}
        <tbody className="divide-y divide-line">
          {items.map((item, index) => {
            const stt = offset + index + 1
            const isClosed = item.status === 'CLOSED'

            return (
              <tr
                key={item.application_id}
                onClick={() => onSelect(item)}
                className="hover:bg-surface cursor-pointer transition-colors group"
                title="Nhấn để xem chi tiết hồ sơ (Step 9: Select application)"
              >
                {/* STT */}
                <td className="py-4 px-4 text-center font-medium text-muted border-r border-line">
                  {stt}
                </td>

                {/* App_id - raw application_id, không prefix app_ */}
                <td className="py-4 px-5 text-center font-mono font-medium text-heading border-r border-line">
                  <span
                    title={item.application_id}
                    className="inline-block px-2.5 py-1 rounded bg-surface text-brand border border-line text-xs font-semibold group-hover:border-brand transition break-all"
                  >
                    {item.application_id}
                  </span>
                </td>

                {/* Tên cty */}
                <td className="py-4 px-5 border-r border-line">
                  <div className="font-semibold text-heading group-hover:text-brand transition">
                    {item.company_name}
                  </div>
                  <div className="text-xs text-muted mt-0.5">
                    MST: <span className="font-mono text-body">{item.tax_code}</span>
                    {item.assigned_analyst_name && (
                      <span className="ml-2 text-muted">
                        • Chuyên viên: <span className="text-body font-medium">{item.assigned_analyst_name}</span>
                      </span>
                    )}
                  </div>
                </td>

                {/* Số tiền vay */}
                <td className="py-4 px-5 text-center border-r border-line">
                  <span
                    className="font-bold text-heading text-base"
                    title={formatCurrencyFull(item.requested_amount, item.currency)}
                  >
                    {formatCurrencyShort(item.requested_amount)}
                  </span>
                  <div className="text-[11px] text-muted">
                    {item.loan_term_months} tháng • {item.facility_type}
                  </div>
                </td>

                {/* Trạng thái - Bắt buộc hiển thị theo cột status trong bảng credit_applications */}
                <td className="py-4 px-5 text-center border-r border-line">
                  {item.status === 'ONBOARDED' && (
                    <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-surface text-heading border border-line">
                      ONBOARDED
                    </span>
                  )}
                  {item.status === 'IN_PROCESSING' && (
                    <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-brand/10 text-brand border border-brand/30">
                      IN_PROCESSING
                    </span>
                  )}
                  {item.status === 'CLOSED' && (
                    <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-surface text-muted border border-line">
                      CLOSED
                    </span>
                  )}
                </td>

                {/* Thao tác matching sketch: [Xử lý] [Đóng hs] */}
                <td className="py-4 px-5 text-center" onClick={(e) => e.stopPropagation()}>
                  <div className="flex items-center justify-center gap-2">
                    {/* Xử lý (Brand button) -> Mở ApplicationDetailView */}
                    <button
                      type="button"
                      onClick={() => onSelect(item)}
                      disabled={isClosed}
                      title={isClosed ? 'Hồ sơ đã đóng' : 'Xem chi tiết & Xử lý hồ sơ'}
                      className="px-3.5 py-1.5 rounded text-xs font-bold bg-brand text-brand-foreground hover:bg-brand-hover transition shadow-2xs disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                    >
                      Xử lý
                    </button>

                    {/* Đóng hs (Red button) */}
                    <button
                      type="button"
                      onClick={() => onClose(item)}
                      disabled={isClosed}
                      title={isClosed ? 'Hồ sơ đã đóng' : 'Đóng hồ sơ vay'}
                      className="px-3.5 py-1.5 rounded text-xs font-bold bg-red-600 text-white hover:bg-red-700 transition shadow-2xs disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                    >
                      Đóng hs
                    </button>
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
