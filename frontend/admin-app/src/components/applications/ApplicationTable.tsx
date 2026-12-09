import { Badge } from '@/components/ui/primitives'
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
    <div className="editorial-panel overflow-x-auto">
      <table className="editorial-table text-left">
        <thead>
          <tr>
            <th className="text-center w-14">STT</th>
            <th>Tên doanh nghiệp</th>
            <th className="text-right w-40">Số tiền vay</th>
            <th className="text-center w-48">Trạng thái</th>
            <th className="text-right w-44">Thao tác</th>
          </tr>
        </thead>

        <tbody>
          {items.map((item, index) => {
            const stt = offset + index + 1
            const isClosed = item.status === 'CLOSED'

            return (
              <tr
                key={item.application_id}
                onClick={() => onSelect(item)}
                className="cursor-pointer group"
                title="Nhấn để xem chi tiết hồ sơ"
              >
                <td className="text-center text-muted tabular-nums">
                  {stt}
                </td>

                <td>
                  <div className="font-medium text-heading group-hover:text-brand transition">
                    {item.company_name}
                  </div>
                  <div className="text-xs text-muted mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5">
                    <span>
                      MST: <span className="font-mono text-body">{item.tax_code}</span>
                    </span>
                    {item.assigned_analyst_name ? (
                      <span>
                        · Chuyên viên: <span className="text-heading">{item.assigned_analyst_name}</span>
                      </span>
                    ) : (
                      <span className="text-[#b45309]">· Chưa phân công</span>
                    )}
                  </div>
                </td>

                <td className="text-right tabular-nums">
                  <span
                    className="font-semibold text-heading text-[15px]"
                    title={formatCurrencyFull(item.requested_amount, item.currency)}
                  >
                    {formatCurrencyShort(item.requested_amount)}
                  </span>
                  <div className="text-[11px] text-muted mt-0.5">
                    {item.loan_term_months} tháng · {item.facility_type}
                  </div>
                </td>

                <td className="text-center">
                  {item.status === 'ONBOARDED' && (
                    <Badge variant="amber">Chờ tiếp nhận</Badge>
                  )}
                  {item.status === 'IN_PROCESSING' && (
                    <div className="space-y-1 flex flex-col items-center">
                      {item.workspace_status === 'CREATED' && (
                        <>
                          {(item.failed_documents ?? 0) > 0 && (item.pending_documents ?? 0) === 0 && (item.indexed_documents ?? 0) === 0 ? (
                            <Badge variant="red">
                              Lỗi xử lý ({item.failed_documents}/{item.total_documents || item.failed_documents})
                            </Badge>
                          ) : (
                            <Badge variant="blue">
                              Đang đọc tài liệu
                              {(item.total_documents ?? 0) > 0 &&
                                ` (${(item.indexed_documents ?? 0) + (item.failed_documents ?? 0)}/${item.total_documents})`}
                            </Badge>
                          )}
                        </>
                      )}
                      {item.workspace_status === 'READY' && (
                        <div className="flex flex-col items-center gap-1">
                          <Badge variant="emerald">
                            Sẵn sàng
                            {(item.total_documents ?? 0) > 0 &&
                              ` (${item.indexed_documents ?? 0}/${item.total_documents})`}
                          </Badge>
                          {(item.failed_documents ?? 0) > 0 && (
                            <span
                              className="text-[11px] font-medium text-[#b45309]"
                              title={item.processing_error || 'Có tài liệu lỗi cần kiểm tra'}
                            >
                              ⚠ {item.failed_documents} tệp lỗi
                            </span>
                          )}
                        </div>
                      )}
                      {!item.workspace_status && (
                        <Badge variant="blue">Đang thẩm định</Badge>
                      )}
                    </div>
                  )}
                  {item.status === 'CLOSED' && (
                    <Badge variant="zinc">Đã đóng</Badge>
                  )}
                </td>

                <td className="text-right" onClick={(e) => e.stopPropagation()}>
                  {isClosed ? (
                    <button
                      type="button"
                      onClick={() => onSelect(item)}
                      className="px-3.5 py-1.5 rounded-full text-xs font-medium border border-line bg-surface-elevated text-body hover:bg-surface hover:text-heading transition cursor-pointer"
                    >
                      Chi tiết
                    </button>
                  ) : (
                    <div className="inline-flex items-center justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => onSelect(item)}
                        title="Xem chi tiết & Xử lý hồ sơ"
                        className="px-3.5 py-1.5 rounded-full text-xs font-medium bg-brand text-brand-foreground hover:bg-brand-hover transition cursor-pointer"
                      >
                        Xử lý
                      </button>

                      <button
                        type="button"
                        onClick={() => onClose(item)}
                        title="Đóng hồ sơ vay"
                        className="px-3 py-1.5 rounded-full text-xs font-medium text-[#be123c] hover:bg-[#ffe8eb] transition cursor-pointer"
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
