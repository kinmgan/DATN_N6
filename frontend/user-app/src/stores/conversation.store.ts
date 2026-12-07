import type {
  AgentStepLogItem,
  BookmarkCreate,
  BookmarkOut,
  FeedbackCreate,
  FeedbackOut,
  IntentLabel,
  ThreadDetailOut,
  ThreadOut,
  TurnOut,
  TurnSseEvent,
  TurnStreamingPhase,
} from '@shared/index'
import { create, type StoreApi } from 'zustand'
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

function upsertTurnInList(turns: TurnOut[], incomingTurn: TurnOut): TurnOut[] {
  const existingIndex = turns.findIndex((t) => t.turn_id === incomingTurn.turn_id)
  if (existingIndex === -1) {
    return [...turns, incomingTurn]
  }
  const next = [...turns]
  next[existingIndex] = incomingTurn
  return next
}

function appendOrUpdateStepLog(
  stepsLog: AgentStepLogItem[],
  item: AgentStepLogItem,
): AgentStepLogItem[] {
  const last = stepsLog[stepsLog.length - 1]
  if (
    last &&
    last.step === item.step &&
    last.phase === item.phase &&
    last.tool === item.tool &&
    last.message === item.message
  ) {
    return stepsLog
  }
  return [...stepsLog, item]
}

const idleStreamingState = {
  pendingQuery: null as string | null,
  activeTurnId: null as string | null,
  activeRunId: null as string | null,
  activeIntent: null as IntentLabel | null,
  streamingPhase: 'idle' as TurnStreamingPhase,
  activeStep: 0,
  activeToolName: null as string | null,
  stepsLog: [] as AgentStepLogItem[],
  statusMessage: null as string | null,
  streamingContent: '',
  abortController: null as AbortController | null,
}

/** Lượt mà agent cần chuyên viên xác nhận tra CIC (chỉ giữ trong phiên, không lưu DB). */
export interface CicConfirmation {
  workspaceId: string
  threadId: string
  query: string
}

interface ConversationState {
  currentThread: ThreadDetailOut | null
  cicConfirmations: Record<string, CicConfirmation>
  isLoadingThread: boolean
  isCreatingThread: boolean
  isSendingTurn: boolean
  threadError: string | null
  sendTurnError: string | null
  pendingQuery: string | null
  activeTurnId: string | null
  activeRunId: string | null
  activeIntent: IntentLabel | null
  streamingPhase: TurnStreamingPhase
  activeStep: number
  activeToolName: string | null
  stepsLog: AgentStepLogItem[]
  statusMessage: string | null
  streamingContent: string
  abortController: AbortController | null
  loadThread: (workspaceId: string, threadId: string) => Promise<ThreadDetailOut>
  renameThread: (
    workspaceId: string,
    threadId: string,
    title: string,
  ) => Promise<ThreadOut>
  sendMessage: (
    workspaceId: string,
    threadId: string,
    query: string,
  ) => Promise<TurnOut | null>
  resumeTurn: (
    workspaceId: string,
    threadId: string,
    turnId: string,
  ) => Promise<TurnOut | null>
  cancelActiveTurn: (
    workspaceId: string,
    threadId: string,
  ) => Promise<TurnOut | null>
  createThreadAndNavigate: (
    workspaceId: string,
    initialQuery: string,
    navigateCallback?: (thread: ThreadDetailOut) => void,
  ) => Promise<ThreadDetailOut>
  saveTurnBookmark: (
    workspaceId: string,
    threadId: string,
    turnId: string,
    payload: BookmarkCreate,
  ) => Promise<BookmarkOut>
  removeTurnBookmark: (
    workspaceId: string,
    threadId: string,
    turnId: string,
  ) => Promise<void>
  submitTurnFeedback: (
    workspaceId: string,
    threadId: string,
    turnId: string,
    payload: FeedbackCreate,
  ) => Promise<FeedbackOut>
  removeTurnFeedback: (
    workspaceId: string,
    threadId: string,
    turnId: string,
  ) => Promise<void>
  clearSendTurnError: () => void
  resetCurrentThread: () => void
}

const initialState = {
  currentThread: null as ThreadDetailOut | null,
  cicConfirmations: {} as Record<string, CicConfirmation>,
  isLoadingThread: false,
  isCreatingThread: false,
  isSendingTurn: false,
  threadError: null as string | null,
  sendTurnError: null as string | null,
  ...idleStreamingState,
}

/** Chạy một luồng SSE của lượt hỏi: câu hỏi mới, hoặc chạy tiếp `resumedTurn`. */
async function runTurnStream(
  set: StoreApi<ConversationState>['setState'],
  get: StoreApi<ConversationState>['getState'],
  workspaceId: string,
  threadId: string,
  query: string,
  resumedTurn: TurnOut | null = null,
): Promise<TurnOut | null> {
  const prevController = get().abortController
  if (prevController) {
    prevController.abort()
  }

  const controller = new AbortController()
  set((state) => ({
    // Chạy tiếp: ẩn lượt cũ trong lúc stream để câu hỏi không hiện hai lần
    currentThread:
      resumedTurn && state.currentThread?.thread_id === threadId
        ? {
            ...state.currentThread,
            turns: state.currentThread.turns.filter(
              (t) => t.turn_id !== resumedTurn.turn_id,
            ),
          }
        : state.currentThread,
    isSendingTurn: true,
    sendTurnError: null,
    pendingQuery: query,
    activeTurnId: resumedTurn?.turn_id ?? null,
    activeRunId: resumedTurn?.investigation_run_id ?? null,
    activeIntent: resumedTurn ? 'INVESTIGATE' : null,
    streamingPhase: 'receiving',
    activeStep: 0,
    activeToolName: null,
    stepsLog: [],
    statusMessage: resumedTurn
      ? 'Đang chạy tiếp lượt điều tra...'
      : 'Đang tiếp nhận câu hỏi...',
    streamingContent: '',
    abortController: controller,
  }))

  let finalTurn: TurnOut | null = null
  let needsCicConfirmation = false
  let streamErrorMessage: string | null = null

  const onEvent = (ev: TurnSseEvent) => {
    switch (ev.type) {
      case 'turn_started':
        set({
          activeTurnId: ev.turn_id,
        })
        break

      case 'status':
        set({
          streamingPhase:
            ev.phase === 'streaming_answer'
              ? 'streaming_answer'
              : 'intent_routing',
          statusMessage: ev.message,
        })
        break

      case 'intent_decided':
        set({
          activeIntent: ev.intent,
        })
        break

      case 'run_started':
        set({
          activeRunId: ev.run_id,
          streamingPhase: 'run_starting',
          statusMessage:
            ev.message ??
            'Đã khởi tạo phiên điều tra. Đang chuẩn bị ngữ cảnh...',
        })
        break

      case 'step': {
        if (ev.phase === 'cic_confirmation_required') {
          needsCicConfirmation = true
        }
        let nextPhase: TurnStreamingPhase = 'thinking_step'
        if (ev.phase === 'tool_execution') {
          nextPhase = 'tool_execution'
        } else if (ev.phase === 'force_final_synthesis') {
          nextPhase = 'force_final_synthesis'
        } else if (ev.step === 0) {
          nextPhase = 'thinking_step_0'
        }

        const stepMessage =
          ev.message ??
          (ev.step === 0
            ? 'Bước 0: Đang suy luận với mô hình AI...'
            : `Bước ${ev.step}: Đang suy luận với mô hình AI...`)

        set((state) => ({
          streamingPhase: nextPhase,
          activeStep: ev.step,
          activeToolName: ev.tool ?? null,
          statusMessage: stepMessage,
          stepsLog: appendOrUpdateStepLog(state.stepsLog, {
            step: ev.step,
            phase: ev.phase ?? nextPhase,
            tool: ev.tool,
            message: stepMessage,
          }),
        }))
        break
      }

      case 'token':
        set((state) => ({
          streamingPhase: 'streaming_answer',
          activeToolName: null,
          statusMessage: 'Đang xuất phản hồi từ mô hình...',
          streamingContent: state.streamingContent + ev.delta,
        }))
        break

      case 'final': {
        finalTurn = ev.turn
        if (needsCicConfirmation) {
          const turnId = ev.turn.turn_id
          set((state) => ({
            cicConfirmations: {
              ...state.cicConfirmations,
              [turnId]: { workspaceId, threadId, query },
            },
          }))
        }
        let updatedSummary: ThreadOut | null = null

        set((state) => {
          if (
            !state.currentThread ||
            state.currentThread.thread_id !== threadId
          ) {
            return {
              isSendingTurn: false,
              sendTurnError: null,
              ...idleStreamingState,
            }
          }

          const updatedThread: ThreadDetailOut = {
            ...state.currentThread,
            updated_at: ev.turn.created_at,
            turns: upsertTurnInList(state.currentThread.turns, ev.turn),
          }
          updatedSummary = toThreadSummary(updatedThread)

          return {
            currentThread: updatedThread,
            isSendingTurn: false,
            sendTurnError: null,
            ...idleStreamingState,
          }
        })

        if (updatedSummary) {
          useWorkspaceStore
            .getState()
            .upsertWorkspaceThread(workspaceId, updatedSummary)
        }
        break
      }

      case 'canceled':
        set({
          isSendingTurn: false,
          ...idleStreamingState,
        })
        break

      case 'error':
        streamErrorMessage =
          ev.message || 'Lỗi hệ thống trong quá trình xử lý câu hỏi'
        break
    }
  }

  try {
    if (resumedTurn) {
      await conversationService.resumeTurn(
        workspaceId,
        threadId,
        resumedTurn.turn_id,
        { onEvent },
        controller.signal,
      )
    } else {
      await conversationService.streamTurn(
        workspaceId,
        threadId,
        { query },
        { onEvent },
        controller.signal,
      )
    }

    if (streamErrorMessage) {
      throw new Error(streamErrorMessage)
    }

    // Phòng trường hợp stream đóng nhưng chưa nhận được frame final và cũng không phải do hủy
    if (!finalTurn && !controller.signal.aborted && get().isSendingTurn) {
      const refreshed = await conversationService.getThread(workspaceId, threadId)
      set({
        currentThread: refreshed,
        isSendingTurn: false,
        ...idleStreamingState,
      })
      useWorkspaceStore
        .getState()
        .upsertWorkspaceThread(workspaceId, toThreadSummary(refreshed))
      finalTurn = refreshed.turns[refreshed.turns.length - 1] ?? null
    }

    return finalTurn
  } catch (error) {
    const isAborted =
      controller.signal.aborted ||
      (error instanceof Error && error.name === 'AbortError') ||
      get().streamingPhase === 'canceling'

    if (isAborted) {
      return null
    }

    set((state) => ({
      // Trả lại lượt cũ ngay, phòng khi không tải lại được thread
      currentThread:
        resumedTurn && state.currentThread?.thread_id === threadId
          ? {
              ...state.currentThread,
              turns: upsertTurnInList(state.currentThread.turns, resumedTurn),
            }
          : state.currentThread,
      isSendingTurn: false,
      ...idleStreamingState,
      sendTurnError: getErrorMessage(
        error,
        resumedTurn
          ? 'Không thể chạy tiếp. Vui lòng thử lại.'
          : 'Không thể gửi câu hỏi. Vui lòng thử lại.',
      ),
    }))

    // Đồng bộ lại danh sách turns nếu Backend đã ghi nhận bản ghi FAILED
    void conversationService
      .getThread(workspaceId, threadId)
      .then((refreshed) => {
        set((state) => {
          if (
            !state.currentThread ||
            state.currentThread.thread_id !== threadId ||
            state.isSendingTurn
          ) {
            return {}
          }
          return { currentThread: refreshed }
        })
      })
      .catch(() => { })

    throw error
  }
}

export const useConversationStore = create<ConversationState>((set, get) => ({
  ...initialState,

  async loadThread(workspaceId: string, threadId: string) {
    const existing = get().currentThread
    const isSameHydratedThread =
      existing !== null &&
      existing.workspace_id === workspaceId &&
      existing.thread_id === threadId

    // Nếu vừa tạo thread mới và đang stream lượt hỏi đáp đầu tiên cho chính thread này,
    // giữ nguyên state hiện tại để không làm gián đoạn tiến trình SSE trên giao diện.
    if (isSameHydratedThread && get().isSendingTurn) {
      return existing
    }

    if (!isSameHydratedThread) {
      get().abortController?.abort()
    }

    set({
      currentThread: isSameHydratedThread ? existing : null,
      isLoadingThread: !isSameHydratedThread,
      threadError: null,
      sendTurnError: null,
      ...(isSameHydratedThread
        ? {}
        : {
            isSendingTurn: false,
            ...idleStreamingState,
          }),
    })

    try {
      const threadDetail = await conversationService.getThread(workspaceId, threadId)
      const activeId = get().activeTurnId
      const pendingQ = get().pendingQuery
      const isStillStreaming = get().isSendingTurn

      const sanitizedTurns = isStillStreaming
        ? threadDetail.turns.filter((t) => {
            if (activeId && t.turn_id === activeId) return false
            if (
              !activeId &&
              pendingQ &&
              t.status === 'PROCESSING' &&
              t.user_query === pendingQ
            ) {
              return false
            }
            return true
          })
        : threadDetail.turns

      const mergedDetail: ThreadDetailOut = {
        ...threadDetail,
        turns: sanitizedTurns,
      }

      set({
        currentThread: mergedDetail,
        isLoadingThread: false,
        threadError: null,
      })
      return mergedDetail
    } catch (error) {
      const message = getErrorMessage(error, 'Không thể tải nội dung cuộc trò chuyện')
      set({
        isLoadingThread: false,
        threadError: isSameHydratedThread ? null : message,
      })
      throw error
    }
  },

  async renameThread(workspaceId: string, threadId: string, title: string) {
    const updated = await conversationService.updateThread(workspaceId, threadId, {
      title,
    })

    set((state) => {
      if (
        !state.currentThread ||
        state.currentThread.workspace_id !== workspaceId ||
        state.currentThread.thread_id !== threadId
      ) {
        return {}
      }

      return {
        currentThread: {
          ...state.currentThread,
          title: updated.title,
          updated_at: updated.updated_at,
        },
      }
    })

    useWorkspaceStore.getState().upsertWorkspaceThread(workspaceId, updated)
    return updated
  },

  async sendMessage(workspaceId: string, threadId: string, query: string) {
    return runTurnStream(set, get, workspaceId, threadId, query)
  },

  async resumeTurn(workspaceId: string, threadId: string, turnId: string) {
    const { currentThread, isSendingTurn } = get()
    const turn = currentThread?.turns.find((t) => t.turn_id === turnId)
    if (isSendingTurn || !turn) return null
    return runTurnStream(set, get, workspaceId, threadId, turn.user_query, turn)
  },

  async cancelActiveTurn(workspaceId: string, threadId: string) {
    const { abortController, activeTurnId, isSendingTurn } = get()
    if (!isSendingTurn && !abortController) {
      return null
    }

    set({
      streamingPhase: 'canceling',
      statusMessage: 'Đang dừng phản hồi...',
    })

    abortController?.abort()

    if (activeTurnId) {
      try {
        const canceledTurn = await conversationService.cancelTurn(
          workspaceId,
          threadId,
          activeTurnId,
        )

        let updatedSummary: ThreadOut | null = null
        set((state) => {
          if (!state.currentThread || state.currentThread.thread_id !== threadId) {
            return {
              isSendingTurn: false,
              sendTurnError: null,
              ...idleStreamingState,
            }
          }

          const updatedThread: ThreadDetailOut = {
            ...state.currentThread,
            updated_at: canceledTurn.created_at,
            turns: upsertTurnInList(state.currentThread.turns, canceledTurn),
          }
          updatedSummary = toThreadSummary(updatedThread)

          return {
            currentThread: updatedThread,
            isSendingTurn: false,
            sendTurnError: null,
            ...idleStreamingState,
          }
        })

        if (updatedSummary) {
          useWorkspaceStore
            .getState()
            .upsertWorkspaceThread(workspaceId, updatedSummary)
        }

        return canceledTurn
      } catch {
        // Fallback tải lại thread nếu gọi cancelTurn gặp lỗi mạng tạm thời
      }
    }

    set({
      isSendingTurn: false,
      sendTurnError: null,
      ...idleStreamingState,
    })

    try {
      const refreshed = await conversationService.getThread(workspaceId, threadId)
      set((state) => {
        if (!state.currentThread || state.currentThread.thread_id !== threadId) {
          return {}
        }
        return { currentThread: refreshed }
      })
    } catch {
      // Bỏ qua lỗi phụ khi làm tươi lại thread sau khi hủy
    }

    return null
  },

  async createThreadAndNavigate(
    workspaceId: string,
    initialQuery: string,
    navigateCallback?: (thread: ThreadDetailOut) => void,
  ) {
    set({ isCreatingThread: true, threadError: null, sendTurnError: null })
    try {
      const trimmedTitle = initialQuery.trim().slice(0, 80)
      const threadDetail = await conversationService.createThread(workspaceId, {
        title: trimmedTitle || 'Cuộc trò chuyện mới',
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

      // Khởi tạo trạng thái stream SSE (đặt isSendingTurn = true đồng bộ) TRƯỚC khi điều hướng
      // để khi ThreadDetailPage mount vào, loadThread() nhận diện ngay luồng đang chạy.
      const sendPromise = get()
        .sendMessage(workspaceId, threadDetail.thread_id, initialQuery)
        .catch(() => {
          // Lỗi gửi câu hỏi đã được ghi nhận vào sendTurnError trong store
        })

      if (navigateCallback) {
        navigateCallback(threadDetail)
      }

      void sendPromise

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

  async saveTurnBookmark(
    workspaceId: string,
    threadId: string,
    turnId: string,
    payload: BookmarkCreate,
  ) {
    const bookmark = await conversationService.upsertBookmark(
      workspaceId,
      threadId,
      turnId,
      payload,
    )

    let matchedTurn: TurnOut | null = null
    let threadTitle: string | null = null

    set((state) => {
      if (
        !state.currentThread ||
        state.currentThread.workspace_id !== workspaceId ||
        state.currentThread.thread_id !== threadId
      ) {
        return {}
      }

      threadTitle = state.currentThread.title
      const nextTurns = state.currentThread.turns.map((turn) => {
        if (turn.turn_id !== turnId) return turn
        const updatedTurn: TurnOut = {
          ...turn,
          bookmark,
        }
        matchedTurn = updatedTurn
        return updatedTurn
      })

      return {
        currentThread: {
          ...state.currentThread,
          turns: nextTurns,
        },
      }
    })

    const wsStore = useWorkspaceStore.getState()
    if (matchedTurn !== null) {
      const turnData: TurnOut = matchedTurn
      wsStore.upsertWorkspaceBookmarkItem(workspaceId, {
        bookmark_id: bookmark.bookmark_id,
        turn_id: bookmark.turn_id,
        thread_id: threadId,
        thread_title: threadTitle,
        user_query: turnData.user_query,
        final_answer: turnData.final_answer,
        note: bookmark.note,
        created_at: bookmark.created_at,
      })
    } else {
      wsStore.updateWorkspaceBookmarkNoteByTurn(
        workspaceId,
        turnId,
        bookmark.note,
      )
    }

    return bookmark
  },

  async removeTurnBookmark(
    workspaceId: string,
    threadId: string,
    turnId: string,
  ) {
    await conversationService.deleteBookmark(workspaceId, threadId, turnId)

    set((state) => {
      if (
        !state.currentThread ||
        state.currentThread.workspace_id !== workspaceId ||
        state.currentThread.thread_id !== threadId
      ) {
        return {}
      }

      return {
        currentThread: {
          ...state.currentThread,
          turns: state.currentThread.turns.map((turn) =>
            turn.turn_id === turnId ? { ...turn, bookmark: null } : turn,
          ),
        },
      }
    })

    useWorkspaceStore
      .getState()
      .removeWorkspaceBookmarkByTurn(workspaceId, turnId)
  },

  async submitTurnFeedback(
    workspaceId: string,
    threadId: string,
    turnId: string,
    payload: FeedbackCreate,
  ) {
    const feedback = await conversationService.upsertFeedback(
      workspaceId,
      threadId,
      turnId,
      payload,
    )

    set((state) => {
      if (
        !state.currentThread ||
        state.currentThread.workspace_id !== workspaceId ||
        state.currentThread.thread_id !== threadId
      ) {
        return {}
      }

      return {
        currentThread: {
          ...state.currentThread,
          turns: state.currentThread.turns.map((turn) =>
            turn.turn_id === turnId ? { ...turn, feedback } : turn,
          ),
        },
      }
    })

    return feedback
  },

  async removeTurnFeedback(
    workspaceId: string,
    threadId: string,
    turnId: string,
  ) {
    await conversationService.deleteFeedback(workspaceId, threadId, turnId)

    set((state) => {
      if (
        !state.currentThread ||
        state.currentThread.workspace_id !== workspaceId ||
        state.currentThread.thread_id !== threadId
      ) {
        return {}
      }

      return {
        currentThread: {
          ...state.currentThread,
          turns: state.currentThread.turns.map((turn) =>
            turn.turn_id === turnId ? { ...turn, feedback: null } : turn,
          ),
        },
      }
    })
  },

  resetCurrentThread() {
    const prevController = get().abortController
    if (prevController) {
      prevController.abort()
    }
    set({ ...initialState })
  },
}))

