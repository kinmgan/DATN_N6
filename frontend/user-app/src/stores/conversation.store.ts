import type { ThreadDetailOut, ThreadOut, TurnOut } from '@shared/index'
import { create } from 'zustand'
import { getErrorMessage } from '@/lib/api-client'
import { conversationService } from '@/services/conversation.service'
import { useWorkspaceStore } from '@/stores/workspace.store'

function toThreadSummary(thread: ThreadDetailOut): ThreadOut {
  return {
    thread_id: thread.thread_id,
    workspace_id: thread.workspace_id,
    title: thread.title,
    created_at: thread.created_at,
    updated_at: thread.updated_at,
  }
}

interface ConversationState {
  currentThread: ThreadDetailOut | null
  isLoadingThread: boolean
  isCreatingThread: boolean
  isSendingTurn: boolean
  threadError: string | null
  sendTurnError: string | null
  loadThread: (workspaceId: string, threadId: string) => Promise<ThreadDetailOut>
  sendMessage: (workspaceId: string, threadId: string, query: string) => Promise<TurnOut>
  createThreadAndNavigate: (
    workspaceId: string,
    initialQuery: string,
    navigateCallback?: (thread: ThreadDetailOut) => void,
  ) => Promise<ThreadDetailOut>
  clearSendTurnError: () => void
  resetCurrentThread: () => void
}

const initialState = {
  currentThread: null as ThreadDetailOut | null,
  isLoadingThread: false,
  isCreatingThread: false,
  isSendingTurn: false,
  threadError: null as string | null,
  sendTurnError: null as string | null,
}

export const useConversationStore = create<ConversationState>((set, get) => ({
  ...initialState,

  async loadThread(workspaceId: string, threadId: string) {
    const existing = get().currentThread
    const isSameHydratedThread =
      existing !== null &&
      existing.workspace_id === workspaceId &&
      existing.thread_id === threadId

    set({
      currentThread: isSameHydratedThread ? existing : null,
      isLoadingThread: !isSameHydratedThread,
      threadError: null,
      sendTurnError: null,
    })

    try {
      const threadDetail = await conversationService.getThread(workspaceId, threadId)
      set({
        currentThread: threadDetail,
        isLoadingThread: false,
        threadError: null,
      })
      return threadDetail
    } catch (error) {
      const message = getErrorMessage(error, 'Không thể tải nội dung cuộc trò chuyện')
      set({
        isLoadingThread: false,
        threadError: isSameHydratedThread ? null : message,
      })
      throw error
    }
  },

  async sendMessage(workspaceId: string, threadId: string, query: string) {
    set({ isSendingTurn: true, sendTurnError: null })
    try {
      const newTurn = await conversationService.createTurn(workspaceId, threadId, {
        query,
      })

      let updatedSummary: ThreadOut | null = null

      set((state) => {
        if (!state.currentThread || state.currentThread.thread_id !== threadId) {
          return { isSendingTurn: false }
        }

        const updatedThread: ThreadDetailOut = {
          ...state.currentThread,
          updated_at: newTurn.created_at,
          turns: [...state.currentThread.turns, newTurn],
        }
        updatedSummary = toThreadSummary(updatedThread)

        return {
          currentThread: updatedThread,
          isSendingTurn: false,
          sendTurnError: null,
        }
      })

      if (updatedSummary) {
        useWorkspaceStore.getState().upsertWorkspaceThread(workspaceId, updatedSummary)
      }

      return newTurn
    } catch (error) {
      set({
        isSendingTurn: false,
        sendTurnError: getErrorMessage(error, 'Không thể gửi câu hỏi. Vui lòng thử lại.'),
      })
      throw error
    }
  },

  async createThreadAndNavigate(
    workspaceId: string,
    initialQuery: string,
    navigateCallback?: (thread: ThreadDetailOut) => void,
  ) {
    set({ isCreatingThread: true, threadError: null, sendTurnError: null })
    try {
      const threadDetail = await conversationService.createThread(workspaceId, {
        initial_query: initialQuery,
      })

      set({
        currentThread: threadDetail,
        isCreatingThread: false,
        isLoadingThread: false,
        threadError: null,
      })

      useWorkspaceStore
        .getState()
        .upsertWorkspaceThread(workspaceId, toThreadSummary(threadDetail))

      if (navigateCallback) {
        navigateCallback(threadDetail)
      }

      return threadDetail
    } catch (error) {
      set({
        isCreatingThread: false,
        threadError: getErrorMessage(error, 'Không thể khởi tạo cuộc trò chuyện mới'),
      })
      throw error
    }
  },

  clearSendTurnError() {
    set({ sendTurnError: null })
  },

  resetCurrentThread() {
    set({ ...initialState })
  },
}))
