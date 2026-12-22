import type { AgentStepLogItem } from '@shared/index'
import { Check, ChevronRight, Loader2 } from 'lucide-react'
import { useState } from 'react'

const TOOL_FRIENDLY_LABELS: Record<string, string> = {
  list_documents: 'Kiểm tra danh mục tài liệu',
  search_documents: 'Tìm kiếm trong hồ sơ doanh nghiệp',
  search_knowledge: 'Tra cứu quy định nội bộ',
  read_handbook: 'Đọc cẩm nang nghiệp vụ',
  query_cic: 'Truy vấn báo cáo CIC',
  query_t24: 'Tra cứu dữ liệu T24',
  calculate: 'Tính toán chỉ số tài chính',
}

export function getFriendlyToolLabel(toolName: string): string {
  return TOOL_FRIENDLY_LABELS[toolName] ?? 'Tra cứu dữ liệu'
}

interface StepGroup {
  number: number
  isSynthesis: boolean
  items: AgentStepLogItem[]
}

// Gom sự kiện theo từng vòng xử lý; bỏ qua câu trạng thái máy móc từ backend
function groupBySteps(stepsLog: AgentStepLogItem[]): StepGroup[] {
  const groups: StepGroup[] = []
  for (const item of stepsLog) {
    const startsRound =
      item.phase.startsWith('thinking_step') || item.phase === 'force_final_synthesis'
    if (startsRound) {
      groups.push({
        number: item.step + 1,
        isSynthesis: item.phase === 'force_final_synthesis',
        items: [],
      })
      continue
    }
    if (groups.length === 0) {
      groups.push({ number: item.step + 1, isSynthesis: false, items: [] })
    }
    groups[groups.length - 1].items.push(item)
  }
  return groups
}

function buildStepSummary(group: StepGroup, isActive: boolean): string {
  const toolCounts = new Map<string, number>()
  for (const { tool } of group.items) {
    if (tool) {
      const label = getFriendlyToolLabel(tool)
      toolCounts.set(label, (toolCounts.get(label) ?? 0) + 1)
    }
  }

  if (toolCounts.size > 0) {
    return Array.from(toolCounts, ([label, count]) =>
      count > 1 ? `${label} (×${count})` : label,
    ).join(' · ')
  }

  if (group.isSynthesis) {
    return isActive ? 'Đang tổng hợp kết luận...' : 'Tổng hợp kết luận'
  }
  if (group.number === 1) {
    return isActive ? 'Đang phân tích câu hỏi...' : 'Phân tích câu hỏi'
  }
  return isActive ? 'Đang tổng hợp và đối chiếu dữ liệu...' : 'Đối chiếu dữ liệu'
}

interface StepTimelineProps {
  stepsLog: AgentStepLogItem[]
  isRunning: boolean
}

export function StepTimeline({ stepsLog, isRunning }: StepTimelineProps) {
  const [openByUser, setOpenByUser] = useState<Record<number, boolean>>({})
  const groups = groupBySteps(stepsLog)

  if (groups.length === 0) return null

  return (
    <ol className="space-y-1.5 border-t border-line/60 pt-2.5">
      {groups.map((group, idx) => {
        const isActive = isRunning && idx === groups.length - 1
        const hasDetails = group.items.length > 0
        const isOpen = hasDetails && Boolean(openByUser[idx])
        const summary = buildStepSummary(group, isActive)

        return (
          <li key={idx} className="text-xs">
            <button
              type="button"
              disabled={!hasDetails}
              aria-expanded={hasDetails ? isOpen : undefined}
              onClick={() => setOpenByUser((curr) => ({ ...curr, [idx]: !isOpen }))}
              className="group/step flex w-full items-center gap-2 py-0.5 text-left enabled:cursor-pointer"
            >
              {isActive ? (
                <Loader2 className="w-3.5 h-3.5 text-brand animate-spin shrink-0" />
              ) : (
                <Check className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
              )}

              <span
                className={`truncate ${
                  isActive ? 'font-medium text-heading' : 'text-muted group-hover/step:text-body'
                }`}
              >
                {summary}
              </span>

              {hasDetails && (
                <ChevronRight
                  className={`ml-auto w-3.5 h-3.5 shrink-0 text-muted/60 transition-transform ${
                    isOpen ? 'rotate-90 text-muted' : 'opacity-0 group-hover/step:opacity-100'
                  }`}
                />
              )}
            </button>

            {isOpen && (
              <ul className="mt-1 ml-[7px] space-y-1 border-l border-line pl-3.5 pb-1">
                {group.items.map((item, itemIdx) => (
                  <li key={itemIdx} className="text-[11px] leading-5 text-muted">
                    {item.message}
                  </li>
                ))}
              </ul>
            )}
          </li>
        )
      })}
    </ol>
  )
}
