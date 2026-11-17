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
        {/* Table Header */}
        <thead className="bg-surface text-heading font-semibold border-b border-line">
          <tr>
            <th className="py-3.5 px-4 text-center w-16 border-r border-line">STT</th>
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
                title="Nhấn để xem chi tiết hồ sơ"
              >
                {/* STT */}
                <td className="py-4 px-4 text-center font-medium text-muted border-r border-line">
                  {stt}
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

                {/* Trạng thái */}
                <td className="py-4 px-5 text-center border-r border-line">
                  {item.status === 'ONBOARDED' && (
                    <div className="font-semibold text-heading group-hover:text-brand transition">
                      ONBOARDED
                    </div>
                  )}
                  {item.status === 'IN_PROCESSING' && (
                    <div className="space-y-1 flex flex-col items-center">
                      <div className="font-semibold text-heading group-hover:text-brand transition">
                        IN_PROCESSING
                      </div>
                      {item.workspace_status === 'CREATED' && (
                        <>
                          {(item.failed_documents ?? 0) > 0 && (item.pending_documents ?? 0) === 0 && (item.indexed_documents ?? 0) === 0 ? (
                            <div
                              className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono bg-red-500/10 text-red-600 border border-red-500/30"
                              title={item.processing_error || 'Lỗi xử lý toàn bộ tài liệu'}
                            >
                              <span className="w-1.5 h-1.5 rounded-full bg-red-500" />
                              WS: ERROR ({item.failed_documents}/{item.total_documents || item.failed_documents})
                            </div>
                          ) : (
                            <div
                              className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono bg-amber-500/10 text-amber-600 border border-amber-500/30"
                              title={item.processing_step || 'Đang xử lý tài liệu'}
                            >
                              <span className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse" />
                              WS: CREATED
                              {(item.total_documents ?? 0) > 0 && (
                                <span>
                                  ({(item.indexed_documents ?? 0) + (item.failed_documents ?? 0)}/{item.total_documents})
                                </span>
                              )}
                            </div>
                          )}
                        </>
                      )}
                      {item.workspace_status === 'READY' && (
                        <div className="flex flex-col items-center gap-1">
                          <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono bg-brand/10 text-brand border border-brand/30">
                            <span className="w-1.5 h-1.5 rounded-full bg-brand" />
                            WS: READY
                            {(item.total_documents ?? 0) > 0 && (
                              <span>
                                ({item.indexed_documents ?? 0}/{item.total_documents})
                              </span>
                            )}
                          </div>
                          {(item.failed_documents ?? 0) > 0 && (
                            <span
                              className="text-[10px] font-medium text-amber-600"
                              title={item.processing_error || 'Có tài liệu lỗi cần kiểm tra'}
                            >
                              ⚠ {item.failed_documents} tệp lỗi
                            </span>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                  {item.status === 'CLOSED' && (
                    <div className="font-semibold text-heading group-hover:text-brand transition">
                      CLOSED
                    </div>
                  )}
                </td>

                {/* Thao tác */}
                <td className="py-4 px-5 text-center" onClick={(e) => e.stopPropagation()}>
                  {isClosed ? (
                    <button
                      type="button"
                      onClick={() => onSelect(item)}
                      className="px-3.5 py-1.5 rounded text-xs font-medium border border-line bg-surface text-body hover:text-heading transition cursor-pointer"
                    >
                      Chi tiết
                    </button>
                  ) : (
                    <div className="flex items-center justify-center gap-2">
                      <button
                        type="button"
                        onClick={() => onSelect(item)}
                        title="Xem chi tiết & Xử lý hồ sơ"
                        className="px-3.5 py-1.5 rounded text-xs font-bold bg-brand text-brand-foreground hover:bg-brand-hover transition shadow-2xs cursor-pointer"
                      >
                        Xử lý
                      </button>

                      <button
                        type="button"
                        onClick={() => onClose(item)}
                        title="Đóng hồ sơ vay"
                        className="px-3.5 py-1.5 rounded text-xs font-bold bg-red-600 text-white hover:bg-red-700 transition shadow-2xs cursor-pointer"
                      >
                        Đóng
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
