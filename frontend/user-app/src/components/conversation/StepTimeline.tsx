import type { AgentStepLogItem } from '@shared/index'
import { Brain, ChevronRight } from 'lucide-react'
import { useState } from 'react'

interface StepGroup {
  number: number
  title: string
  items: AgentStepLogItem[]
}

// Mỗi vòng suy luận mở một bước; lượt gọi tool và các sự kiện phụ nằm trong bước đó.
function groupBySteps(stepsLog: AgentStepLogItem[]): StepGroup[] {
  const groups: StepGroup[] = []
  for (const item of stepsLog) {
    const startsRound =
      item.phase.startsWith('thinking_step') || item.phase === 'force_final_synthesis'
    if (startsRound) {
      groups.push({
        number: item.step + 1,
        title: item.message.replace(/^Bước \d+:\s*/, ''),
        items: [],
      })
      continue
    }
    // Luồng nối lại có thể bắt đầu bằng sự kiện tool, chưa có vòng suy luận nào đứng trước
    if (groups.length === 0) {
      groups.push({ number: item.step, title: 'Tra cứu dữ liệu', items: [] })
    }
    groups[groups.length - 1].items.push(item)
  }
  return groups
}

function summarizeTools(items: AgentStepLogItem[]): string {
  const counts = new Map<string, number>()
  for (const { tool } of items) {
    if (tool) counts.set(tool, (counts.get(tool) ?? 0) + 1)
  }
  return Array.from(counts, ([tool, n]) => (n > 1 ? `${tool} ×${n}` : tool)).join(', ')
}

interface StepTimelineProps {
  stepsLog: AgentStepLogItem[]
  stepCount: number
  // Bước cuối còn đang chạy (chưa chuyển sang xuất câu trả lời)
  isRunning: boolean
}

export function StepTimeline({ stepsLog, stepCount, isRunning }: StepTimelineProps) {
  // Người dùng bấm mở/đóng thì giữ nguyên lựa chọn đó, không tự đóng theo tiến trình nữa
  const [openByUser, setOpenByUser] = useState<Record<number, boolean>>({})
  const groups = groupBySteps(stepsLog)

  return (
    <div className="rounded-xl border border-line/80 bg-surface/60 px-3 py-3 space-y-2.5">
      <div className="text-[11px] font-semibold text-muted uppercase tracking-wider">
        Tiến trình suy luận & tra cứu ReAct ({stepCount} bước)
      </div>
      <ol className="space-y-2.5">
        {groups.map((group, idx) => {
          const isActive = isRunning && idx === groups.length - 1
          const hasItems = group.items.length > 0
          const isOpen = hasItems && (openByUser[idx] ?? isActive)
          const toolSummary = summarizeTools(group.items)

          return (
            <li key={idx} className="text-xs">
              <button
                type="button"
                disabled={!hasItems}
                aria-expanded={hasItems ? isOpen : undefined}
                onClick={() => setOpenByUser((curr) => ({ ...curr, [idx]: !isOpen }))}
                className="flex w-full items-center gap-2 text-left enabled:cursor-pointer"
              >
                {isActive ? (
                  <Brain className="w-3.5 h-3.5 text-accent animate-pulse shrink-0" />
                ) : (
                  <ChevronRight
                    className={`w-3.5 h-3.5 shrink-0 text-muted transition-transform ${
                      isOpen ? 'rotate-90' : ''
                    } ${hasItems ? '' : 'invisible'}`}
                  />
                )}
                <span
                  className={`truncate ${isActive ? 'font-medium text-heading' : 'text-body'}`}
                >
                  Bước {group.number}: {group.title}
                </span>
                {!isOpen && toolSummary && (
                  <span className="ml-auto truncate pl-2 font-mono text-[10px] text-muted">
                    {toolSummary}
                  </span>
                )}
              </button>
              {isOpen && (
                <ul className="mt-1.5 ml-[7px] space-y-1.5 border-l border-line pl-3.5">
                  {group.items.map((item, itemIdx) => (
                    <li key={itemIdx} className="text-[11px] leading-5 text-muted">
                      {item.message}
                      {item.tool && (
                        <code className="ml-1.5 font-mono text-[10px]">{item.tool}</code>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
