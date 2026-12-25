import { ArrowLeft } from 'lucide-react'

export default function WorkspacesIndexPage() {
  return (
    <div className="min-h-full flex flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-xl space-y-6 text-center">
        <div className="space-y-2.5">
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-heading">
            Hôm nay bạn dự định thẩm định hồ sơ nào?
          </h1>
          <p className="text-sm text-muted max-w-lg mx-auto leading-relaxed">
            Chọn một hồ sơ ở bảng bên trái để mở tờ trình thẩm định.
          </p>
        </div>

        <div className="inline-flex flex-wrap items-center justify-center gap-x-2.5 gap-y-1.5 rounded-xl border border-line/80 bg-surface/60 px-4 py-2.5 text-xs text-muted">
          <span className="inline-flex items-center gap-1.5 font-medium text-heading">
            <ArrowLeft className="w-3.5 h-3.5 text-brand" />
            1. Chọn hồ sơ bên trái
          </span>
          <span className="text-line">→</span>
          <span>2. Kiểm tra sàng lọc &amp; điểm cần làm rõ</span>
          <span className="text-line">→</span>
          <span>3. Tự viết kết luận thẩm định</span>
        </div>
      </div>
    </div>
  )
}
