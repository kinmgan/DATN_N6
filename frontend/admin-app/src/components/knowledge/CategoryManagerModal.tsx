import { useState } from 'react'
import { Check, Pencil, Plus, Trash2, X } from 'lucide-react'
import type { KnowledgeCategoryOut } from '@/services/knowledgeService'
import { getApiErrorMessage, knowledgeService } from '@/services/knowledgeService'
import { Button, ErrorAlert, Input, Modal } from '@/components/ui/primitives'

interface Props {
  categories: KnowledgeCategoryOut[]
  onClose: () => void
  onChanged: () => void
}

export function CategoryManagerModal({ categories, onClose, onChanged }: Props) {
  const [newTitle, setNewTitle] = useState('')
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingTitle, setEditingTitle] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleCreate = async () => {
    const clean = newTitle.trim()
    if (!clean) {
      setError('Vui lòng nhập tên danh mục.')
      return
    }
    setError('')
    setLoading(true)
    try {
      await knowledgeService.createCategory(clean)
      setNewTitle('')
      onChanged()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const handleUpdate = async (categoryId: string) => {
    const clean = editingTitle.trim()
    if (!clean) {
      setError('Tên danh mục không được để trống.')
      return
    }
    setError('')
    setLoading(true)
    try {
      await knowledgeService.updateCategory(categoryId, clean)
      setEditingId(null)
      onChanged()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const handleDelete = async (cat: KnowledgeCategoryOut) => {
    setError('')
    setLoading(true)
    try {
      await knowledgeService.deleteCategory(cat.knowledge_category_id)
      onChanged()
    } catch (err) {
      setError(getApiErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal title="Quản lý danh mục tri thức" onClose={onClose}>
      <div className="space-y-4">
        {error && <ErrorAlert message={error} />}

        <div className="flex gap-2">
          <div className="flex-1">
            <Input
              placeholder="Tên danh mục mới (vd: Quy chế tín dụng)"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleCreate()}
              disabled={loading}
            />
          </div>
          <Button onClick={handleCreate} loading={loading}>
            <Plus className="w-4 h-4" /> Thêm
          </Button>
        </div>

        <div className="border border-line rounded-lg divide-y divide-line max-h-72 overflow-y-auto">
          {categories.length === 0 ? (
            <div className="p-4 text-center text-sm text-muted">Chưa có danh mục nào.</div>
          ) : (
            categories.map((cat) => {
              const isEditing = editingId === cat.knowledge_category_id
              return (
                <div
                  key={cat.knowledge_category_id}
                  className="flex items-center justify-between gap-2 px-3 py-2.5 bg-page"
                >
                  {isEditing ? (
                    <div className="flex items-center gap-2 flex-1">
                      <Input
                        value={editingTitle}
                        onChange={(e) => setEditingTitle(e.target.value)}
                        onKeyDown={(e) => e.key === 'Enter' && handleUpdate(cat.knowledge_category_id)}
                        disabled={loading}
                        className="py-1 text-sm"
                      />
                      <button
                        type="button"
                        onClick={() => handleUpdate(cat.knowledge_category_id)}
                        disabled={loading}
                        className="p-1.5 rounded-md text-brand hover:bg-surface cursor-pointer"
                        title="Lưu"
                      >
                        <Check className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        disabled={loading}
                        className="p-1.5 rounded-md text-muted hover:bg-surface cursor-pointer"
                        title="Hủy"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  ) : (
                    <>
                      <div className="min-w-0 flex-1">
                        <div className="text-sm font-medium text-heading truncate">{cat.title}</div>
                        <div className="text-xs text-muted">{cat.document_count ?? 0} tài liệu</div>
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(cat.knowledge_category_id)
                            setEditingTitle(cat.title)
                            setError('')
                          }}
                          disabled={loading}
                          className="p-1.5 rounded-md text-muted hover:text-heading hover:bg-surface cursor-pointer"
                          title="Đổi tên"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(cat)}
                          disabled={loading}
                          className="p-1.5 rounded-md text-muted hover:text-red-600 hover:bg-red-50 cursor-pointer"
                          title="Xóa danh mục"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </>
                  )}
                </div>
              )
            })
          )}
        </div>
      </div>
    </Modal>
  )
}
