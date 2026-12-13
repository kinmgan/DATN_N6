import type { ThreadOut, WorkspaceBookmarkOut, WorkspaceOut } from '@shared/index'
import { create } from 'zustand'
import { getErrorMessage } from '@/lib/api-client'
import { workspaceService } from '@/services/workspace.service'

const WORKSPACE_LIST_PAGE_SIZE = 50

interface WorkspaceState {
  workspaces: WorkspaceOut[]
  isLoadingWorkspaces: boolean
  workspacesError: string | null
  threadsByWorkspace: Record<string, ThreadOut[]>
  totalThreadsByWorkspace: Record<string, number>
  hasMoreThreadsByWorkspace: Record<string, boolean>
  loadingThreadsByWorkspace: Record<string, boolean>
  loadingMoreThreadsByWorkspace: Record<string, boolean>
  bookmarksByWorkspace: Record<string, WorkspaceBookmarkOut[]>
  totalBookmarksByWorkspace: Record<string, number>
  hasMoreBookmarksByWorkspace: Record<string, boolean>
  loadingBookmarksByWorkspace: Record<string, boolean>
  loadingMoreBookmarksByWorkspace: Record<string, boolean>
  isSidebarOpen: boolean
  fetchWorkspaces: () => Promise<WorkspaceOut[]>
  fetchWorkspaceThreads: (workspaceId: string) => Promise<ThreadOut[]>
  loadMoreWorkspaceThreads: (workspaceId: string) => Promise<ThreadOut[]>
  fetchWorkspaceBookmarks: (workspaceId: string) => Promise<WorkspaceBookmarkOut[]>
  loadMoreWorkspaceBookmarks: (workspaceId: string) => Promise<WorkspaceBookmarkOut[]>
  upsertWorkspaceThread: (workspaceId: string, thread: ThreadOut) => void
  upsertWorkspaceBookmarkItem: (
    workspaceId: string,
    item: WorkspaceBookmarkOut,
  ) => void
  updateWorkspaceBookmarkNoteByTurn: (
    workspaceId: string,
    turnId: string,
    note: string | null,
  ) => void
  removeWorkspaceBookmarkByTurn: (workspaceId: string, turnId: string) => void
  toggleSidebar: () => void
  setSidebarOpen: (open: boolean) => void
  reset: () => void
}

const initialState = {
  workspaces: [] as WorkspaceOut[],
  isLoadingWorkspaces: false,
  workspacesError: null as string | null,
  threadsByWorkspace: {} as Record<string, ThreadOut[]>,
  totalThreadsByWorkspace: {} as Record<string, number>,
  hasMoreThreadsByWorkspace: {} as Record<string, boolean>,
  loadingThreadsByWorkspace: {} as Record<string, boolean>,
  loadingMoreThreadsByWorkspace: {} as Record<string, boolean>,
  bookmarksByWorkspace: {} as Record<string, WorkspaceBookmarkOut[]>,
  totalBookmarksByWorkspace: {} as Record<string, number>,
  hasMoreBookmarksByWorkspace: {} as Record<string, boolean>,
  loadingBookmarksByWorkspace: {} as Record<string, boolean>,
  loadingMoreBookmarksByWorkspace: {} as Record<string, boolean>,
  isSidebarOpen: typeof window === 'undefined' || window.innerWidth >= 768,
}

export const useWorkspaceStore = create<WorkspaceState>((set, get) => ({
  ...initialState,

  async fetchWorkspaces() {
    set({ isLoadingWorkspaces: true, workspacesError: null })
    try {
      const workspaces = await workspaceService.listWorkspaces()
      set({ workspaces, isLoadingWorkspaces: false })
      return workspaces
    } catch (error) {
      set({
        isLoadingWorkspaces: false,
        workspacesError: getErrorMessage(error, 'Không thể tải danh sách không gian thẩm định'),
      })
      throw error
    }
  },

  async fetchWorkspaceThreads(workspaceId: string) {
    set((state) => ({
      loadingThreadsByWorkspace: {
        ...state.loadingThreadsByWorkspace,
        [workspaceId]: true,
      },
    }))
    try {
      const { items: threads, total } = await workspaceService.listThreads(workspaceId, {
        offset: 0,
        limit: WORKSPACE_LIST_PAGE_SIZE,
      })
      const resolvedTotal = Math.max(total, threads.length)
      const hasMore = threads.length > 0 && threads.length < resolvedTotal
      set((state) => ({
        threadsByWorkspace: {
          ...state.threadsByWorkspace,
          [workspaceId]: threads,
        },
        totalThreadsByWorkspace: {
          ...state.totalThreadsByWorkspace,
          [workspaceId]: resolvedTotal,
        },
        hasMoreThreadsByWorkspace: {
          ...state.hasMoreThreadsByWorkspace,
          [workspaceId]: hasMore,
        },
        loadingThreadsByWorkspace: {
          ...state.loadingThreadsByWorkspace,
          [workspaceId]: false,
        },
      }))
      return threads
    } catch (error) {
      set((state) => ({
        loadingThreadsByWorkspace: {
          ...state.loadingThreadsByWorkspace,
          [workspaceId]: false,
        },
      }))
      throw error
    }
  },

  async loadMoreWorkspaceThreads(workspaceId: string) {
    const currentState = get()
    if (
      currentState.loadingThreadsByWorkspace[workspaceId] ||
      currentState.loadingMoreThreadsByWorkspace[workspaceId] ||
      !currentState.hasMoreThreadsByWorkspace[workspaceId]
    ) {
      return currentState.threadsByWorkspace[workspaceId] ?? []
    }

    const currentItems = currentState.threadsByWorkspace[workspaceId] ?? []
    set((state) => ({
      loadingMoreThreadsByWorkspace: {
        ...state.loadingMoreThreadsByWorkspace,
        [workspaceId]: true,
      },
    }))
    try {
      const { items, total } = await workspaceService.listThreads(workspaceId, {
        offset: currentItems.length,
        limit: WORKSPACE_LIST_PAGE_SIZE,
      })
      let mergedResult = currentItems
      set((state) => {
        const latest = state.threadsByWorkspace[workspaceId] ?? []
        const seen = new Set(latest.map((t) => t.thread_id))
        const appended = items.filter((t) => !seen.has(t.thread_id))
        const merged = [...latest, ...appended]
        mergedResult = merged
        const resolvedTotal = Math.max(total, merged.length)
        const hasMore = items.length > 0 && merged.length < resolvedTotal
        return {
          threadsByWorkspace: {
            ...state.threadsByWorkspace,
            [workspaceId]: merged,
          },
          totalThreadsByWorkspace: {
            ...state.totalThreadsByWorkspace,
            [workspaceId]: resolvedTotal,
          },
          hasMoreThreadsByWorkspace: {
            ...state.hasMoreThreadsByWorkspace,
            [workspaceId]: hasMore,
          },
          loadingMoreThreadsByWorkspace: {
            ...state.loadingMoreThreadsByWorkspace,
            [workspaceId]: false,
          },
        }
      })
      return mergedResult
    } catch (error) {
      set((state) => ({
        loadingMoreThreadsByWorkspace: {
          ...state.loadingMoreThreadsByWorkspace,
          [workspaceId]: false,
        },
      }))
      throw error
    }
  },

  async fetchWorkspaceBookmarks(workspaceId: string) {
    set((state) => ({
      loadingBookmarksByWorkspace: {
        ...state.loadingBookmarksByWorkspace,
        [workspaceId]: true,
      },
    }))
    try {
      const { items: bookmarks, total } = await workspaceService.listBookmarks(
        workspaceId,
        {
          offset: 0,
          limit: WORKSPACE_LIST_PAGE_SIZE,
        },
      )
      const resolvedTotal = Math.max(total, bookmarks.length)
      const hasMore = bookmarks.length > 0 && bookmarks.length < resolvedTotal
      set((state) => ({
        bookmarksByWorkspace: {
          ...state.bookmarksByWorkspace,
          [workspaceId]: bookmarks,
        },
        totalBookmarksByWorkspace: {
          ...state.totalBookmarksByWorkspace,
          [workspaceId]: resolvedTotal,
        },
        hasMoreBookmarksByWorkspace: {
          ...state.hasMoreBookmarksByWorkspace,
          [workspaceId]: hasMore,
        },
        loadingBookmarksByWorkspace: {
          ...state.loadingBookmarksByWorkspace,
          [workspaceId]: false,
        },
      }))
      return bookmarks
    } catch (error) {
      set((state) => ({
        loadingBookmarksByWorkspace: {
          ...state.loadingBookmarksByWorkspace,
          [workspaceId]: false,
        },
      }))
      throw error
    }
  },

  async loadMoreWorkspaceBookmarks(workspaceId: string) {
    const currentState = get()
    if (
      currentState.loadingBookmarksByWorkspace[workspaceId] ||
      currentState.loadingMoreBookmarksByWorkspace[workspaceId] ||
      !currentState.hasMoreBookmarksByWorkspace[workspaceId]
    ) {
      return currentState.bookmarksByWorkspace[workspaceId] ?? []
    }

    const currentItems = currentState.bookmarksByWorkspace[workspaceId] ?? []
    set((state) => ({
      loadingMoreBookmarksByWorkspace: {
        ...state.loadingMoreBookmarksByWorkspace,
        [workspaceId]: true,
      },
    }))
    try {
      const { items, total } = await workspaceService.listBookmarks(workspaceId, {
        offset: currentItems.length,
        limit: WORKSPACE_LIST_PAGE_SIZE,
      })
      let mergedResult = currentItems
      set((state) => {
        const latest = state.bookmarksByWorkspace[workspaceId] ?? []
        const seen = new Set(latest.map((bm) => bm.bookmark_id))
        const appended = items.filter((bm) => !seen.has(bm.bookmark_id))
        const merged = [...latest, ...appended]
        mergedResult = merged
        const resolvedTotal = Math.max(total, merged.length)
        const hasMore = items.length > 0 && merged.length < resolvedTotal
        return {
          bookmarksByWorkspace: {
            ...state.bookmarksByWorkspace,
            [workspaceId]: merged,
          },
          totalBookmarksByWorkspace: {
            ...state.totalBookmarksByWorkspace,
            [workspaceId]: resolvedTotal,
          },
          hasMoreBookmarksByWorkspace: {
            ...state.hasMoreBookmarksByWorkspace,
            [workspaceId]: hasMore,
          },
          loadingMoreBookmarksByWorkspace: {
            ...state.loadingMoreBookmarksByWorkspace,
            [workspaceId]: false,
          },
        }
      })
      return mergedResult
    } catch (error) {
      set((state) => ({
        loadingMoreBookmarksByWorkspace: {
          ...state.loadingMoreBookmarksByWorkspace,
          [workspaceId]: false,
        },
      }))
      throw error
    }
  },

  upsertWorkspaceThread(workspaceId: string, thread: ThreadOut) {
    set((state) => {
      const existing = state.threadsByWorkspace[workspaceId] ?? []
      const existed = existing.some((item) => item.thread_id === thread.thread_id)
      const filtered = existing.filter((item) => item.thread_id !== thread.thread_id)
      const next = [thread, ...filtered].sort(
        (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime(),
      )
      const prevTotal = state.totalThreadsByWorkspace[workspaceId]
      const isNewlyCreated = !existed && thread.created_at === thread.updated_at
      const nextTotal =
        prevTotal !== undefined
          ? Math.max(isNewlyCreated ? prevTotal + 1 : prevTotal, next.length)
          : next.length

      const existingBookmarks = state.bookmarksByWorkspace[workspaceId]
      const nextBookmarks = existingBookmarks
        ? existingBookmarks.map((bm) =>
            bm.thread_id === thread.thread_id
              ? { ...bm, thread_title: thread.title }
              : bm,
          )
        : undefined

      return {
        threadsByWorkspace: {
          ...state.threadsByWorkspace,
          [workspaceId]: next,
        },
        totalThreadsByWorkspace: {
          ...state.totalThreadsByWorkspace,
          [workspaceId]: nextTotal,
        },
        ...(nextBookmarks
          ? {
              bookmarksByWorkspace: {
                ...state.bookmarksByWorkspace,
                [workspaceId]: nextBookmarks,
              },
            }
          : {}),
      }
    })
  },

  upsertWorkspaceBookmarkItem(workspaceId: string, item: WorkspaceBookmarkOut) {
    set((state) => {
      const existing = state.bookmarksByWorkspace[workspaceId] ?? []
      const existingIndex = existing.findIndex(
        (bm) => bm.turn_id === item.turn_id || bm.bookmark_id === item.bookmark_id,
      )
      if (existingIndex === -1) {
        const nextList = [item, ...existing]
        const prevTotal = state.totalBookmarksByWorkspace[workspaceId]
        const nextTotal =
          prevTotal !== undefined
            ? Math.max(prevTotal + 1, nextList.length)
            : nextList.length
        return {
          bookmarksByWorkspace: {
            ...state.bookmarksByWorkspace,
            [workspaceId]: nextList,
          },
          totalBookmarksByWorkspace: {
            ...state.totalBookmarksByWorkspace,
            [workspaceId]: nextTotal,
          },
        }
      }
      const next = [...existing]
      next[existingIndex] = item
      return {
        bookmarksByWorkspace: {
          ...state.bookmarksByWorkspace,
          [workspaceId]: next,
        },
      }
    })
  },

  updateWorkspaceBookmarkNoteByTurn(
    workspaceId: string,
    turnId: string,
    note: string | null,
  ) {
    set((state) => {
      const existing = state.bookmarksByWorkspace[workspaceId]
      if (!existing) return {}
      return {
        bookmarksByWorkspace: {
          ...state.bookmarksByWorkspace,
          [workspaceId]: existing.map((bm) =>
            bm.turn_id === turnId ? { ...bm, note } : bm,
          ),
        },
      }
    })
  },

  removeWorkspaceBookmarkByTurn(workspaceId: string, turnId: string) {
    set((state) => {
      const existing = state.bookmarksByWorkspace[workspaceId]
      const prevTotal = state.totalBookmarksByWorkspace[workspaceId]
      if (!existing && prevTotal === undefined) return {}
      const nextList = existing
        ? existing.filter((bm) => bm.turn_id !== turnId)
        : undefined
      const nextTotal =
        prevTotal !== undefined
          ? Math.max(nextList?.length ?? 0, prevTotal - 1)
          : undefined
      return {
        ...(nextList
          ? {
              bookmarksByWorkspace: {
                ...state.bookmarksByWorkspace,
                [workspaceId]: nextList,
              },
            }
          : {}),
        ...(nextTotal !== undefined
          ? {
              totalBookmarksByWorkspace: {
                ...state.totalBookmarksByWorkspace,
                [workspaceId]: nextTotal,
              },
            }
          : {}),
      }
    })
  },

  toggleSidebar() {
    set((state) => ({ isSidebarOpen: !state.isSidebarOpen }))
  },

  setSidebarOpen(open: boolean) {
    set({ isSidebarOpen: open })
  },

  reset() {
    set({ ...initialState })
  },
}))

