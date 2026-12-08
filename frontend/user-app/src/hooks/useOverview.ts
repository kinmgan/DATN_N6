import type { OverviewOut, OverviewSectionOut } from '@shared/index'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  isAwaitingNewResult,
  PENDING_TIMEOUT_MS,
  type PendingMap,
  POLL_INTERVAL_MS,
  shouldPoll,
  sortSections,
} from '@/components/overview/overviewUtils'
import { getErrorMessage } from '@/lib/api-client'
import { overviewService } from '@/services/overview.service'

export interface UseOverviewResult {
  overview: OverviewOut | undefined
  sections: OverviewSectionOut[]
  pending: PendingMap
  isLoading: boolean
  isError: boolean
  error: unknown
  refetch: () => void
  anyBusy: boolean
  actionError: string | null
  setActionError: (message: string | null) => void
  refreshSection: (sectionId: string) => void
  refreshAll: () => void
}

/** Dữ liệu và thao tác của trang/khung Tổng quan: tải, tự sinh bù, hỏi lại định kỳ khi còn khối đang sinh */
export function useOverview(workspaceId: string): UseOverviewResult {
  const queryClient = useQueryClient()
  const [pending, setPending] = useState<PendingMap>({})
  const [actionError, setActionError] = useState<string | null>(null)
  const autoRequestedRef = useRef(false)

  const overviewKey = useMemo(() => ['overview', workspaceId] as const, [workspaceId])

  const overviewQuery = useQuery({
    queryKey: overviewKey,
    queryFn: () => overviewService.getOverview(workspaceId),
    // Chỉ hỏi lại định kỳ khi còn khối đang được tổng hợp
    refetchInterval: (query) =>
      shouldPoll(query.state.data, pending) ? POLL_INTERVAL_MS : false,
  })
  const overview: OverviewOut | undefined = overviewQuery.data

  const generateMutation = useMutation({
    mutationFn: (sectionIds?: string[]) =>
      overviewService.generateOverview(workspaceId, sectionIds),
    onSuccess: (resp) => {
      const current = queryClient.getQueryData<OverviewOut>(overviewKey)
      const ids = resp.accepted_section_ids
      if (current && ids.length > 0) {
        setPending((prev) => {
          const next = { ...prev }
          for (const id of ids) {
            const section = current.sections.find((s) => s.section_id === id)
            next[id] = { prevTurnId: section?.result?.turn_id ?? null }
          }
          return next
        })
        window.setTimeout(() => {
          setPending((prev) => {
            const next = { ...prev }
            for (const id of ids) delete next[id]
            return next
          })
        }, PENDING_TIMEOUT_MS)
      }
      void queryClient.invalidateQueries({ queryKey: overviewKey })
    },
    onError: (error) => {
      setActionError(getErrorMessage(error, 'Không thể cập nhật tổng quan. Vui lòng thử lại.'))
    },
  })
  const { mutate: requestGenerate } = generateMutation

  // Sinh bù: chỉ khi máy chủ báo hồ sơ chưa có nội dung nào, và chỉ yêu cầu một lần
  useEffect(() => {
    if (overview?.needs_generation && !autoRequestedRef.current) {
      autoRequestedRef.current = true
      requestGenerate(undefined)
    }
  }, [overview?.needs_generation, requestGenerate])

  const handleRefresh = useCallback(
    (sectionId: string) => {
      setActionError(null)
      requestGenerate([sectionId])
    },
    [requestGenerate],
  )

  const handleRefreshAll = useCallback(() => {
    setActionError(null)
    requestGenerate(undefined)
  }, [requestGenerate])

  const sections = useMemo(() => sortSections(overview?.sections ?? []), [overview])
  const anyBusy =
    generateMutation.isPending ||
    Boolean(overview?.is_generating) ||
    sections.some((s) => isAwaitingNewResult(s, pending))

  return {
    overview,
    sections,
    pending,
    isLoading: overviewQuery.isLoading,
    isError: overviewQuery.isError,
    error: overviewQuery.error,
    refetch: () => void overviewQuery.refetch(),
    anyBusy,
    actionError,
    setActionError,
    refreshSection: handleRefresh,
    refreshAll: handleRefreshAll,
  }
}
