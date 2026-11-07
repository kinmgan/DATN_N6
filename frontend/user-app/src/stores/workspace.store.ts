import type { ThreadOut, WorkspaceBookmarkOut, WorkspaceOut } from '@shared/index'
import { create } from 'zustand'
import { getErrorMessage } from '@/lib/api-client'
import { workspaceService } from '@/services/workspace.service'

interface WorkspaceState {
  workspaces: WorkspaceOut[]
  isLoadingWorkspaces: boolean
  workspacesError: string | null
  threadsByWorkspace: Record<string, ThreadOut[]>
  loadingThreadsByWorkspace: Record<string, boolean>
  bookmarksByWorkspace: Record<string, WorkspaceBookmarkOut[]>
  loadingBookmarksByWorkspace: Record<string, boolean>
  isSidebarOpen: boolean
  fetchWorkspaces: () => Promise<WorkspaceOut[]>
  fetchWorkspaceThreads: (workspaceId: string) => Promise<ThreadOut[]>
  fetchWorkspaceBookmarks: (workspaceId: string) => Promise<WorkspaceBookmarkOut[]>
  upsertWorkspaceThread: (workspaceId: string, thread: ThreadOut) => void
  toggleSidebar: () => void
  setSidebarOpen: (open: boolean) => void
  reset: () => void
}

const initialState = {
  workspaces: [] as WorkspaceOut[],
  isLoadingWorkspaces: false,
  workspacesError: null as string | null,
  threadsByWorkspace: {} as Record<string, ThreadOut[]>,
  loadingThreadsByWorkspace: {} as Record<string, boolean>,
  bookmarksByWorkspace: {} as Record<string, WorkspaceBookmarkOut[]>,
  loadingBookmarksByWorkspace: {} as Record<string, boolean>,
  isSidebarOpen: true,
}

export const useWorkspaceStore = create<WorkspaceState>((set) => ({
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
      const threads = await workspaceService.listThreads(workspaceId)
      set((state) => ({
        threadsByWorkspace: {
          ...state.threadsByWorkspace,
          [workspaceId]: threads,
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

  async fetchWorkspaceBookmarks(workspaceId: string) {
    set((state) => ({
      loadingBookmarksByWorkspace: {
        ...state.loadingBookmarksByWorkspace,
        [workspaceId]: true,
      },
    }))
    try {
      const bookmarks = await workspaceService.listBookmarks(workspaceId)
      set((state) => ({
        bookmarksByWorkspace: {
          ...state.bookmarksByWorkspace,
          [workspaceId]: bookmarks,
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

  upsertWorkspaceThread(workspaceId: string, thread: ThreadOut) {
    set((state) => {
      const existing = state.threadsByWorkspace[workspaceId] ?? []
      const filtered = existing.filter((item) => item.thread_id !== thread.thread_id)
      return {
        threadsByWorkspace: {
          ...state.threadsByWorkspace,
          [workspaceId]: [thread, ...filtered],
        },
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

