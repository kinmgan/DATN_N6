import { Lightbulb } from 'lucide-react'

/** Hướng dẫn viết câu hỏi cho bot (theo Phụ lục A của kế hoạch) */
export function PromptGuide() {
  return (
    <div className="rounded-lg border border-line bg-surface p-3 text-xs text-body">
      <div className="flex items-center gap-1.5 font-semibold text-heading mb-1.5">
        <Lightbulb className="w-3.5 h-3.5 text-brand" />
        Gợi ý viết câu hỏi cho bot
      </div>
      <ul className="list-disc pl-4 space-y-1">
        <li>Hỏi cụ thể, nêu rõ cách trình bày mong muốn (danh sách, bảng).</li>
        <li>
          Yêu cầu bot ghi &quot;Không tìm thấy thông tin trong hồ sơ&quot; khi thiếu, không suy
          đoán.
        </li>
        <li>Mỗi khối chỉ hỏi một chủ đề.</li>
      </ul>
      <p className="mt-2 text-muted">
        Ví dụ: &quot;Liệt kê tài sản bảo đảm: loại tài sản, chủ sở hữu, giấy tờ pháp lý, giá trị
        định giá. Trình bày dạng bảng.&quot;
      </p>
    </div>
  )
}
