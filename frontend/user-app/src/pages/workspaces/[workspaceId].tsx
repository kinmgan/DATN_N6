import { ArrowLeft } from 'lucide-react'
import { Link, useParams } from 'react-router'

export default function WorkspaceDetailPage() {
  const { workspaceId } = useParams<{ workspaceId: string }>()

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 p-8">
      <div className="max-w-5xl mx-auto space-y-6">
        <Link
          to="/workspaces"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-blue-600 hover:underline"
        >
          <ArrowLeft className="w-4 h-4" /> Quay lại danh sách
        </Link>

        <div className="bg-white border border-slate-200 rounded-xl p-6">
          <h1 className="text-2xl font-bold">
            Chi tiết Không gian Thẩm định: <span className="text-blue-600">{workspaceId}</span>
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            File: <code>src/pages/workspaces/[workspaceId].tsx</code> • URL:{' '}
            <code>/workspaces/{workspaceId}</code>
          </p>
        </div>
      </div>
    </div>
  )
}

