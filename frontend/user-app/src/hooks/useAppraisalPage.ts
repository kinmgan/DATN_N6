import type { AppraisalPageDetail } from '@shared/index'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useState } from 'react'
import { appraisalService } from '@/services/appraisal.service'

const POLL_MS = 4000
const PENDING_TIMEOUT_MS = 10 * 60 * 1000

/** Section vừa bấm sinh lại mà chưa có lần sinh mới: id section -> id lần sinh trước đó */
type PendingMap = Record<string, string | null>

function activePending(pending: PendingMap, data: AppraisalPageDetail | undefined): string[] {
  return Object.entries(pending)
    .filter(([sectionId, previous]) => {
      const current = data?.sections[sectionId]?.generation?.generation_id ?? null
      return current === previous
    })
    .map(([sectionId]) => sectionId)
}

/** Trang thẩm định: tải dữ liệu, poll khi có section đang sinh hoặc vừa xếp hàng sinh lại. */
export function useAppraisalPage(workspaceId: string, pageId: string | undefined) {
  const queryClient = useQueryClient()
  const [pending, setPending] = useState<PendingMap>({})

  const query = useQuery({
    queryKey: ['appraisal-page', workspaceId, pageId],
    queryFn: () => appraisalService.getPage(workspaceId, pageId as string),
    enabled: Boolean(pageId),
    refetchInterval: (q) => {
      const data = q.state.data
      if (!data) return false
      const generating = Object.values(data.sections).some((s) => s.status === 'GENERATING')
      return generating || activePending(pending, data).length > 0 ? POLL_MS : false
    },
  })

  const markPending = useCallback((sectionId: string, previousGenerationId: string | null) => {
    setPending((prev) => ({ ...prev, [sectionId]: previousGenerationId }))
    // Worker không nhận job thì thôi chờ, tránh poll mãi
    window.setTimeout(() => {
      setPending((prev) => {
        const next = { ...prev }
        delete next[sectionId]
        return next
      })
    }, PENDING_TIMEOUT_MS)
  }, [])

  const invalidate = useCallback(
    () => queryClient.invalidateQueries({ queryKey: ['appraisal-page', workspaceId, pageId] }),
    [queryClient, workspaceId, pageId],
  )

  const isBusy = (sectionId: string): boolean =>
    query.data?.sections[sectionId]?.status === 'GENERATING' ||
    activePending(pending, query.data).includes(sectionId)

  return { ...query, markPending, invalidate, isBusy }
}
