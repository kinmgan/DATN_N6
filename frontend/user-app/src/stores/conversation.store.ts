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

const idleFlatStreamState = {
  isSendingTurn: false,
  sendTurnError: null as string | null,
  ...idleStreamingState,
}

export interface ThreadStreamState {
  workspaceId: string
  threadId: string
  isSendingTurn: boolean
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
}

function toFlatStreamState(stream?: ThreadStreamState) {
  if (!stream) {
    return { ...idleFlatStreamState }
  }
  return {
    isSendingTurn: stream.isSendingTurn,
    sendTurnError: stream.sendTurnError,
    pendingQuery: stream.pendingQuery,
    activeTurnId: stream.activeTurnId,
    activeRunId: stream.activeRunId,
    activeIntent: stream.activeIntent,
    streamingPhase: stream.streamingPhase,
    activeStep: stream.activeStep,
    activeToolName: stream.activeToolName,
    stepsLog: stream.stepsLog,
    statusMessage: stream.statusMessage,
    streamingContent: stream.streamingContent,
    abortController: stream.abortController,
  }
}

function isViewedThread(
  state: Pick<ConversationState, 'viewingThreadId' | 'currentThread'>,
  threadId: string,
): boolean {
  if (state.viewingThreadId !== null) {
    return state.viewingThreadId === threadId
  }
  return state.currentThread?.thread_id === threadId
}

/** Lượt mà agent cần chuyên viên xác nhận tra CIC (chỉ giữ trong phiên, không lưu DB). */
export interface CicConfirmation {
  workspaceId: string
  threadId: string
  query: string
}

interface ConversationState {
  currentThread: ThreadDetailOut | null
  viewingThreadId: string | null
  streamsByThread: Record<string, ThreadStreamState>
  unattachableTurnIds: Record<string, true>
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
    turnIdOverride?: string,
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
  leaveCurrentThread: () => void
  resetCurrentThread: () => void
}

const initialState = {
  currentThread: null as ThreadDetailOut | null,
  viewingThreadId: null as string | null,
  streamsByThread: {} as Record<string, ThreadStreamState>,
  unattachableTurnIds: {} as Record<string, true>,
  cicConfirmations: {} as Record<string, CicConfirmation>,
  isLoadingThread: false,
  isCreatingThread: false,
  threadError: null as string | null,
  ...idleFlatStreamState,
}

/** Chạy một luồng SSE của lượt hỏi: câu hỏi mới, chạy tiếp `resumedTurn`, hoặc nối lại `attachExistingTurn`. */
async function runTurnStream(
  set: StoreApi<ConversationState>['setState'],
  get: StoreApi<ConversationState>['getState'],
  workspaceId: string,
  threadId: string,
  query: string,
  resumedTurn: TurnOut | null = null,
  attachExistingTurn: TurnOut | null = null,
): Promise<TurnOut | null> {
  const prevStream = get().streamsByThread[threadId]
  if (prevStream?.abortController) {
    prevStream.abortController.abort()
  }

  const hiddenTurn = resumedTurn ?? attachExistingTurn
  const controller = new AbortController()
  const initialStream: ThreadStreamState = {
    workspaceId,
    threadId,
    isSendingTurn: true,
    sendTurnError: null,
    pendingQuery: query,
    activeTurnId: hiddenTurn?.turn_id ?? null,
    activeRunId: hiddenTurn?.investigation_run_id ?? null,
    activeIntent: hiddenTurn?.investigation_run_id
      ? 'INVESTIGATE'
      : resumedTurn
        ? 'INVESTIGATE'
        : null,
    streamingPhase: 'receiving',
    activeStep: 0,
    activeToolName: null,
    stepsLog: [],
    statusMessage: attachExistingTurn
      ? 'Đang nối lại luồng phản hồi trực tiếp...'
      : resumedTurn
        ? 'Đang chạy tiếp lượt điều tra...'
        : 'Đang tiếp nhận câu hỏi...',
    streamingContent: '',
    abortController: controller,
  }

  set((state) => {
    const nextStreams = {
      ...state.streamsByThread,
      [threadId]: initialStream,
    }
    return {
      // Ẩn bản ghi cũ / đang PROCESSING trong lúc stream để câu hỏi không hiện hai lần
      currentThread:
        hiddenTurn && state.currentThread?.thread_id === threadId
          ? {
              ...state.currentThread,
              turns: state.currentThread.turns.filter(
                (t) => t.turn_id !== hiddenTurn.turn_id,
              ),
            }
          : state.currentThread,
      streamsByThread: nextStreams,
      ...(isViewedThread(state, threadId) ? toFlatStreamState(initialStream) : {}),
    }
  })

  let finalTurn: TurnOut | null = null
  let receivedCanceledEvent = false
  let needsCicConfirmation = false
  let streamErrorMessage: string | null = null

  const patchActiveStream = (
    updater: (curr: ThreadStreamState) => Partial<ThreadStreamState>,
  ) => {
    set((state) => {
      const curr = state.streamsByThread[threadId]
      if (!curr || curr.abortController !== controller) {
        return {}
      }
      const nextStream: ThreadStreamState = {
        ...curr,
        ...updater(curr),
      }
      return {
        streamsByThread: {
          ...state.streamsByThread,
          [threadId]: nextStream,
        },
        ...(isViewedThread(state, threadId) ? toFlatStreamState(nextStream) : {}),
      }
    })
  }

  const clearActiveStream = (errorMsg: string | null = null) => {
    set((state) => {
      const curr = state.streamsByThread[threadId]
      if (curr && curr.abortController !== controller) {
        return {}
      }
      const nextStreams = { ...state.streamsByThread }
      if (errorMsg) {
        nextStreams[threadId] = {
          workspaceId,
          threadId,
          ...idleFlatStreamState,
          sendTurnError: errorMsg,
        }
      } else {
        delete nextStreams[threadId]
      }
      return {
        streamsByThread: nextStreams,
        ...(isViewedThread(state, threadId)
          ? toFlatStreamState(nextStreams[threadId])
          : {}),
      }
    })
  }

  const onEvent = (ev: TurnSseEvent) => {
    switch (ev.type) {
      case 'turn_started':
        patchActiveStream(() => ({
          activeTurnId: ev.turn_id,
        }))
        break

      case 'status':
        patchActiveStream(() => ({
          streamingPhase:
            ev.phase === 'streaming_answer'
              ? 'streaming_answer'
              : 'intent_routing',
          statusMessage: ev.message,
        }))
        break

      case 'intent_decided':
        patchActiveStream(() => ({
          activeIntent: ev.intent,
        }))
        break

      case 'run_started':
        patchActiveStream(() => ({
          activeRunId: ev.run_id,
          streamingPhase: 'run_starting',
          statusMessage:
            ev.message ??
            'Đã khởi tạo phiên điều tra. Đang chuẩn bị ngữ cảnh...',
        }))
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
            ? 'Bước 1: Đang suy luận với mô hình AI...'
            : `Bước ${ev.step + 1}: Đang suy luận với mô hình AI...`)

        patchActiveStream((curr) => ({
          streamingPhase: nextPhase,
          activeStep: ev.step,
          activeToolName: ev.tool ?? null,
          statusMessage: stepMessage,
          stepsLog: appendOrUpdateStepLog(curr.stepsLog, {
            step: ev.step,
            phase: ev.phase ?? nextPhase,
            tool: ev.tool,
            message: stepMessage,
          }),
        }))
        break
      }

      case 'token':
        patchActiveStream((curr) => ({
          streamingPhase: 'streaming_answer',
          activeToolName: null,
          statusMessage: 'Đang xuất phản hồi từ mô hình...',
          streamingContent: curr.streamingContent + ev.delta,
        }))
        break

      case 'final': {
        finalTurn = ev.turn
        let updatedSummary: ThreadOut | null = null

        set((state) => {
          const curr = state.streamsByThread[threadId]
          if (curr && curr.abortController !== controller) {
            return {}
          }
          const nextStreams = { ...state.streamsByThread }
          delete nextStreams[threadId]

          const nextConfirmations = needsCicConfirmation
            ? {
                ...state.cicConfirmations,
                [ev.turn.turn_id]: { workspaceId, threadId, query },
              }
            : state.cicConfirmations

          if (
            !state.currentThread ||
            state.currentThread.thread_id !== threadId
          ) {
            return {
              streamsByThread: nextStreams,
              cicConfirmations: nextConfirmations,
              ...(isViewedThread(state, threadId) ? idleFlatStreamState : {}),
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
            streamsByThread: nextStreams,
            cicConfirmations: nextConfirmations,
            ...(isViewedThread(state, threadId) ? idleFlatStreamState : {}),
          }
        })

        const wsState = useWorkspaceStore.getState()
        if (updatedSummary) {
          wsState.upsertWorkspaceThread(workspaceId, updatedSummary)
        } else {
          const existingWsThread = (wsState.threadsByWorkspace[workspaceId] ?? []).find(
            (item) => item.thread_id === threadId,
          )
          if (existingWsThread) {
            wsState.upsertWorkspaceThread(workspaceId, {
              ...existingWsThread,
              updated_at: ev.turn.created_at,
            })
          }
        }
        break
      }

      case 'canceled':
        receivedCanceledEvent = true
        clearActiveStream(null)
        break

      case 'error':
        streamErrorMessage =
          ev.message || 'Lỗi hệ thống trong quá trình xử lý câu hỏi'
        break
    }
  }

  try {
    if (attachExistingTurn) {
      const { attached } = await conversationService.attachTurnStream(
        workspaceId,
        threadId,
        attachExistingTurn.turn_id,
        { onEvent },
        controller.signal,
      )
      if (!attached) {
        // Tiến trình hiện tại không còn giữ luồng trong RAM (vd. server vừa khởi động lại):
        // trả lại lượt PROCESSING để cơ chế thăm dò định kỳ xử lý, không lặp lại gọi /stream.
        set((state) => {
          const curr = state.streamsByThread[threadId]
          if (curr && curr.abortController !== controller) {
            return {}
          }
          const nextStreams = { ...state.streamsByThread }
          delete nextStreams[threadId]
          return {
            unattachableTurnIds: {
              ...state.unattachableTurnIds,
              [attachExistingTurn.turn_id]: true,
            },
            currentThread:
              state.currentThread?.thread_id === threadId
                ? {
                    ...state.currentThread,
                    turns: upsertTurnInList(
                      state.currentThread.turns,
                      attachExistingTurn,
                    ),
                  }
                : state.currentThread,
            streamsByThread: nextStreams,
            ...(isViewedThread(state, threadId) ? idleFlatStreamState : {}),
          }
        })
        return null
      }
    } else if (resumedTurn) {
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

    // Đồng bộ lại thread từ DB nếu stream đóng bởi sự kiện canceled hoặc kết thúc mà chưa nhận frame final
    const stillMarkedSending = Boolean(get().streamsByThread[threadId]?.isSendingTurn)
    if (
      !finalTurn &&
      !controller.signal.aborted &&
      (stillMarkedSending || receivedCanceledEvent)
    ) {
      const refreshed = await conversationService.getThread(workspaceId, threadId)
      clearActiveStream(null)
      set((state) => {
        if (!state.currentThread || state.currentThread.thread_id !== threadId) {
          return {}
        }
        return { currentThread: refreshed }
      })
      useWorkspaceStore
        .getState()
        .upsertWorkspaceThread(workspaceId, toThreadSummary(refreshed))
      finalTurn = refreshed.turns[refreshed.turns.length - 1] ?? null
    }

    return finalTurn
  } catch (error) {
    const currPhase = get().streamsByThread[threadId]?.streamingPhase
    const isAborted =
      controller.signal.aborted ||
      (error instanceof Error && error.name === 'AbortError') ||
      currPhase === 'canceling'

    if (isAborted) {
      return null
    }

    const errMsg = getErrorMessage(
      error,
      attachExistingTurn
        ? 'Không thể đồng bộ luồng phản hồi đang chạy.'
        : resumedTurn
          ? 'Không thể chạy tiếp. Vui lòng thử lại.'
          : 'Không thể gửi câu hỏi. Vui lòng thử lại.',
    )

    if (hiddenTurn) {
      set((state) => ({
        currentThread:
          state.currentThread?.thread_id === threadId
            ? {
                ...state.currentThread,
                turns: upsertTurnInList(state.currentThread.turns, hiddenTurn),
              }
            : state.currentThread,
      }))
    }
    clearActiveStream(errMsg)

    // Đồng bộ lại danh sách turns nếu Backend đã ghi nhận bản ghi FAILED
    void conversationService
      .getThread(workspaceId, threadId)
      .then((refreshed) => {
        set((state) => {
          if (
            !state.currentThread ||
            state.currentThread.thread_id !== threadId ||
            state.streamsByThread[threadId]?.isSendingTurn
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
    const existingStream = get().streamsByThread[threadId]

    // Nếu đang ở sẵn thread này và luồng SSE của nó vẫn đang chạy trực tiếp,
    // giữ nguyên state hiện tại để không làm gián đoạn tiến trình SSE trên giao diện.
    if (isSameHydratedThread && existingStream?.isSendingTurn) {
      set({
        viewingThreadId: threadId,
        ...toFlatStreamState(existingStream),
      })
      return existing
    }

    set({
      viewingThreadId: threadId,
      currentThread: isSameHydratedThread ? existing : null,
      isLoadingThread: !isSameHydratedThread,
      threadError: null,
      ...toFlatStreamState(existingStream),
    })

    try {
      const threadDetail = await conversationService.getThread(workspaceId, threadId)
      const streamNow = get().streamsByThread[threadId]
      const activeId = streamNow?.activeTurnId ?? null
      const pendingQ = streamNow?.pendingQuery ?? null
      const isStillStreaming = Boolean(streamNow?.isSendingTurn)

      if (!isStillStreaming) {
        const lastTurn = threadDetail.turns[threadDetail.turns.length - 1]
        const canReattach =
          lastTurn !== undefined &&
          (lastTurn.status === 'PROCESSING' || lastTurn.status === 'RECEIVED') &&
          !get().unattachableTurnIds[lastTurn.turn_id]

        if (canReattach) {
          const withoutPending: ThreadDetailOut = {
            ...threadDetail,
            turns: threadDetail.turns.slice(0, -1),
          }
          if (get().viewingThreadId === threadId) {
            set({
              currentThread: withoutPending,
              isLoadingThread: false,
              threadError: null,
            })
          }
          void runTurnStream(
            set,
            get,
            workspaceId,
            threadId,
            lastTurn.user_query,
            null,
            lastTurn,
          ).catch(() => {
            // Đã xử lý fallback và thông báo lỗi bên trong runTurnStream
          })
          return get().currentThread ?? withoutPending
        }
      }

      const sanitizedTurns = isStillStreaming
        ? threadDetail.turns.filter((t) => {
            if (activeId && t.turn_id === activeId) return false
            if (
              !activeId &&
              pendingQ &&
              (t.status === 'PROCESSING' || t.status === 'RECEIVED') &&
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

      if (get().viewingThreadId === threadId) {
        set({
          currentThread: mergedDetail,
          isLoadingThread: false,
          threadError: null,
          ...toFlatStreamState(get().streamsByThread[threadId]),
        })
      }
      return mergedDetail
    } catch (error) {
      const message = getErrorMessage(error, 'Không thể tải nội dung cuộc trò chuyện')
      if (get().viewingThreadId === threadId) {
        set({
          isLoadingThread: false,
          threadError: isSameHydratedThread ? null : message,
        })
      }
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
    const { currentThread, streamsByThread } = get()
    const turn = currentThread?.turns.find((t) => t.turn_id === turnId)
    if (streamsByThread[threadId]?.isSendingTurn || !turn) return null
    return runTurnStream(set, get, workspaceId, threadId, turn.user_query, turn)
  },

  async cancelActiveTurn(
    workspaceId: string,
    threadId: string,
    turnIdOverride?: string,
  ) {
    const stream = get().streamsByThread[threadId]
    const targetTurnId = turnIdOverride ?? stream?.activeTurnId ?? null
    if (!stream?.isSendingTurn && !stream?.abortController && !targetTurnId) {
      return null
    }

    if (stream) {
      const cancelingStream: ThreadStreamState = {
        ...stream,
        streamingPhase: 'canceling',
        statusMessage: 'Đang dừng phản hồi...',
      }
      set((state) => ({
        streamsByThread: {
          ...state.streamsByThread,
          [threadId]: cancelingStream,
        },
        ...(isViewedThread(state, threadId)
          ? toFlatStreamState(cancelingStream)
          : {}),
      }))
      stream.abortController?.abort()
    }

    if (targetTurnId) {
      try {
        const canceledTurn = await conversationService.cancelTurn(
          workspaceId,
          threadId,
          targetTurnId,
        )

        let updatedSummary: ThreadOut | null = null
        set((state) => {
          const nextStreams = { ...state.streamsByThread }
          delete nextStreams[threadId]

          if (!state.currentThread || state.currentThread.thread_id !== threadId) {
            return {
              streamsByThread: nextStreams,
              ...(isViewedThread(state, threadId) ? idleFlatStreamState : {}),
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
            streamsByThread: nextStreams,
            ...(isViewedThread(state, threadId) ? idleFlatStreamState : {}),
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

    set((state) => {
      const nextStreams = { ...state.streamsByThread }
      delete nextStreams[threadId]
      return {
        streamsByThread: nextStreams,
        ...(isViewedThread(state, threadId) ? idleFlatStreamState : {}),
      }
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
        viewingThreadId: threadDetail.thread_id,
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
    set((state) => {
      const targetId = state.viewingThreadId ?? state.currentThread?.thread_id ?? null
      if (!targetId || !state.streamsByThread[targetId]) {
        return { sendTurnError: null }
      }
      const curr = state.streamsByThread[targetId]
      const nextStreams = { ...state.streamsByThread }
      if (curr.isSendingTurn) {
        nextStreams[targetId] = { ...curr, sendTurnError: null }
      } else {
        delete nextStreams[targetId]
      }
      return {
        streamsByThread: nextStreams,
        sendTurnError: null,
      }
    })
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

  leaveCurrentThread() {
    set({
      currentThread: null,
      viewingThreadId: null,
      isLoadingThread: false,
      threadError: null,
      ...idleFlatStreamState,
    })
  },

  resetCurrentThread() {
    for (const stream of Object.values(get().streamsByThread)) {
      stream.abortController?.abort()
    }
    set({ ...initialState })
  },
}))

