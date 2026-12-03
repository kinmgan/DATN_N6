/**
 * Trang Quản lý Mẫu tổng quan – Admin
 * URL: /overview-templates
 *
 * Danh sách template: tên, mô tả, số khối, nhãn "Đang dùng".
 * Thao tác: Tạo, Kích hoạt, Xóa (có hộp xác nhận). Chỉ một template được kích hoạt tại một thời điểm.
 */

import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { LayoutTemplate, Plus, RefreshCw, Trash2, Zap } from 'lucide-react'
import type { OverviewTemplate } from '@shared/index'
import { Badge, Button, EmptyState, ErrorAlert, Spinner } from '@/components/ui/primitives'
import { ConfirmModal } from '@/components/overview-templates/ConfirmModal'
import { TemplateFormModal } from '@/components/overview-templates/TemplateFormModal'
import { Toast } from '@/components/overview-templates/Toast'
import { useToast } from '@/hooks/useToast'
import { describeOverviewError, overviewTemplatesService } from '@/services/overviewTemplatesService'

type DialogState =
  | { type: 'create' }
  | { type: 'activate'; template: OverviewTemplate }
  | { type: 'delete'; template: OverviewTemplate }
  | null

export default function OverviewTemplatesPage() {
  const navigate = useNavigate()
  const [templates, setTemplates] = useState<OverviewTemplate[]>([])
  const [loading, setLoading] = useState(true)
  const [fetchError, setFetchError] = useState('')
  const [dialog, setDialog] = useState<DialogState>(null)
  const { toast, showSuccess, dismiss } = useToast()

  // reloadKey đổi -> tải lại; setState chỉ gọi trong callback bất đồng bộ (tránh setState đồng bộ trong effect)
  const [reloadKey, setReloadKey] = useState(0)
  const fetchTemplates = useCallback(() => {
    setLoading(true)
    setReloadKey((k) => k + 1)
  }, [])

  useEffect(() => {
    let cancelled = false
    overviewTemplatesService
      .list()
      .then((data) => {
        if (cancelled) return
        setTemplates(data)
        setFetchError('')
      })
      .catch((err: unknown) => {
        if (cancelled) return
        setFetchError(describeOverviewError(err, 'Không thể tải danh sách mẫu. Vui lòng thử lại.'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [reloadKey])

  const active = templates.find((t) => t.is_active)

  return (
    <div className="space-y-6">
      <Toast toast={toast} onClose={dismiss} />

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-surface border border-line text-brand">
            <LayoutTemplate className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold font-heading text-heading leading-none">
              Mẫu tổng quan
            </h1>
            <p className="text-sm text-muted mt-1">
              Cấu hình các khối thông tin chuyên viên thấy ở trang Tổng quan của hồ sơ
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <Button variant="outline" onClick={() => fetchTemplates()} disabled={loading}>
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            <span className="hidden sm:inline">Làm mới</span>
          </Button>
          <Button onClick={() => setDialog({ type: 'create' })}>
            <Plus className="w-4 h-4" />
            Tạo mẫu
          </Button>
        </div>
      </div>

      {!loading && !fetchError && !active && templates.length > 0 && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          Chưa có mẫu nào đang được sử dụng nên trang Tổng quan của chuyên viên sẽ trống. Hãy kích
          hoạt một mẫu.
        </div>
      )}

      {fetchError && <ErrorAlert message={fetchError} />}

      {loading ? (
        <div className="flex justify-center py-16">
          <Spinner className="w-8 h-8" />
        </div>
      ) : templates.length === 0 && !fetchError ? (
        <div className="bg-surface border border-line rounded-xl">
          <EmptyState message="Chưa có mẫu tổng quan nào. Bấm “Tạo mẫu” để bắt đầu." />
        </div>
      ) : (
        <div className="bg-surface border border-line rounded-xl overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-muted border-b border-line">
                <th className="px-4 py-3 font-medium">Tên mẫu</th>
                <th className="px-4 py-3 font-medium hidden md:table-cell">Mô tả</th>
                <th className="px-4 py-3 font-medium text-center">Số khối</th>
                <th className="px-4 py-3 font-medium text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {templates.map((t) => (
                <tr
                  key={t.template_id}
                  className="border-b border-line last:border-0 hover:bg-page/60 cursor-pointer"
                  onClick={() => navigate(`/overview-templates/${t.template_id}`)}
                >
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-heading">{t.name}</span>
                      {t.is_active && <Badge variant="emerald">Đang dùng</Badge>}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-body hidden md:table-cell max-w-sm">
                    <span className="line-clamp-2">{t.description || '—'}</span>
                  </td>
                  <td className="px-4 py-3 text-center text-heading">{t.section_count}</td>
                  <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                    <div className="flex justify-end gap-2">
                      {!t.is_active && (
                        <Button
                          variant="outline"
                          onClick={() => setDialog({ type: 'activate', template: t })}
                          title="Kích hoạt mẫu này"
                        >
                          <Zap className="w-4 h-4" />
                          <span className="hidden lg:inline">Kích hoạt</span>
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        disabled={t.is_active}
                        onClick={() => setDialog({ type: 'delete', template: t })}
                        title={
                          t.is_active
                            ? 'Không thể xóa mẫu đang dùng; hãy kích hoạt mẫu khác trước'
                            : 'Xóa mẫu'
                        }
                      >
                        <Trash2 className="w-4 h-4 text-red-600" />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {dialog?.type === 'create' && (
        <TemplateFormModal
          onClose={() => setDialog(null)}
          onSaved={(saved) => {
            setDialog(null)
            navigate(`/overview-templates/${saved.template_id}`)
          }}
        />
      )}

      {dialog?.type === 'activate' && (
        <ConfirmModal
          title="Kích hoạt mẫu tổng quan"
          tone="primary"
          confirmLabel="Kích hoạt"
          describeError={(e) => describeOverviewError(e, 'Không thể kích hoạt mẫu.')}
          onClose={() => setDialog(null)}
          onConfirm={async () => {
            await overviewTemplatesService.activate(dialog.template.template_id)
            setDialog(null)
            showSuccess(`Đã kích hoạt mẫu “${dialog.template.name}”.`)
            fetchTemplates()
          }}
        >
          <p>
            Kích hoạt <strong className="text-heading">{dialog.template.name}</strong>
            {active ? (
              <>
                {' '}
                sẽ thay thế mẫu đang dùng <strong className="text-heading">{active.name}</strong>.
              </>
            ) : (
              '.'
            )}
          </p>
          <p>Chuyên viên sẽ thấy bố cục mới ở trang Tổng quan.</p>
        </ConfirmModal>
      )}

      {dialog?.type === 'delete' && (
        <ConfirmModal
          title="Xác nhận xóa mẫu"
          confirmLabel="Xóa mẫu"
          describeError={(e) => describeOverviewError(e, 'Không thể xóa mẫu.')}
          onClose={() => setDialog(null)}
          onConfirm={async () => {
            await overviewTemplatesService.remove(dialog.template.template_id)
            setDialog(null)
            showSuccess(`Đã xóa mẫu “${dialog.template.name}”.`)
            fetchTemplates()
          }}
        >
          <p>
            Bạn sắp xóa mẫu <strong className="text-heading">{dialog.template.name}</strong> cùng
            toàn bộ khối bên trong.
          </p>
          <p>Thao tác này không thể hoàn tác. Mẫu đã có kết quả tổng quan của hồ sơ sẽ không xóa được.</p>
        </ConfirmModal>
      )}
    </div>
  )
}
