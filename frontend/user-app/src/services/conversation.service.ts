import type {
  BookmarkCreate,
  BookmarkOut,
  FeedbackCreate,
  FeedbackOut,
  ThreadCreate,
  ThreadDetailOut,
  ThreadOut,
  ThreadUpdateRequest,
  TurnCreate,
  TurnOut,
  TurnSseEvent,
} from '@shared/index'
import { ACCESS_TOKEN_KEY, apiClient } from '@/lib/api-client'

function parseSseBlock(block: string): TurnSseEvent | null {
  const lines = block.split('\n')
  const dataLines: string[] = []

  for (const rawLine of lines) {
    const line = rawLine.trim()
    if (!line || line.startsWith(':')) continue
    if (line.startsWith('data:')) {
      dataLines.push(line.slice(5).trim())
    }
  }

  if (dataLines.length === 0) return null
  const jsonPayload = dataLines.join('\n')
  try {
    return JSON.parse(jsonPayload) as TurnSseEvent
  } catch {
    return null
  }
}

function buildSseHeaders(withJsonBody: boolean): Record<string, string> {
  const token = localStorage.getItem(ACCESS_TOKEN_KEY)
  const headers: Record<string, string> = {
    Accept: 'text/event-stream',
  }
  if (withJsonBody) {
    headers['Content-Type'] = 'application/json'
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }
  return headers
}

async function throwSseHttpError(response: Response): Promise<never> {
  if (response.status === 401) {
    localStorage.removeItem(ACCESS_TOKEN_KEY)
  }
  let errorMessage = `Không thể kết nối luồng phản hồi (HTTP ${response.status})`
  try {
    const errorBody = (await response.json()) as {
      error?: { message?: string }
      detail?: string
    }
    if (errorBody?.error?.message) {
      errorMessage = errorBody.error.message
    } else if (typeof errorBody?.detail === 'string') {
      errorMessage = errorBody.detail
    }
  } catch {
    // Giữ nguyên thông báo mặc định nếu response không phải JSON
  }
  throw new Error(errorMessage)
}

async function consumeSseResponse(
  response: Response,
  callbacks: { onEvent: (ev: TurnSseEvent) => void },
): Promise<void> {
  if (!response.body) {
    throw new Error('Trình duyệt không hỗ trợ luồng dữ liệu (ReadableStream)')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
      const blocks = buffer.split('\n\n')
      buffer = blocks.pop() ?? ''

      for (const block of blocks) {
        const parsed = parseSseBlock(block)
        if (parsed) {
          callbacks.onEvent(parsed)
        }
      }
    }

    buffer += decoder.decode().replace(/\r\n/g, '\n')
    if (buffer.trim()) {
      const parsed = parseSseBlock(buffer)
      if (parsed) {
        callbacks.onEvent(parsed)
      }
    }
  } finally {
    reader.releaseLock()
  }
}

/** POST một endpoint SSE của lượt hỏi và phát từng sự kiện. */
async function postTurnStream(
  path: string,
  payload: TurnCreate | undefined,
  callbacks: { onEvent: (ev: TurnSseEvent) => void },
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(path, {
    method: 'POST',
    headers: buildSseHeaders(payload !== undefined),
    body: payload === undefined ? undefined : JSON.stringify(payload),
    signal,
  })

  if (!response.ok) {
    await throwSseHttpError(response)
  }

  await consumeSseResponse(response, callbacks)
}

/** GET nối lại vào luồng SSE của một lượt đang chạy nền (204 nếu tiến trình không còn giữ luồng trong RAM). */
async function getTurnStream(
  path: string,
  callbacks: { onEvent: (ev: TurnSseEvent) => void },
  signal?: AbortSignal,
): Promise<{ attached: boolean }> {
  const response = await fetch(path, {
    method: 'GET',
    headers: buildSseHeaders(false),
    signal,
  })

  if (response.status === 204) {
    return { attached: false }
  }

  if (!response.ok) {
    await throwSseHttpError(response)
  }

  await consumeSseResponse(response, callbacks)
  return { attached: true }
}

export const conversationService = {
  async createThread(
    workspaceId: string,
    payload: ThreadCreate,
  ): Promise<ThreadDetailOut> {
    const { data } = await apiClient.post<ThreadDetailOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads`,
      payload,
    )
    return data
  },

  async getThread(
    workspaceId: string,
    threadId: string,
  ): Promise<ThreadDetailOut> {
    const { data } = await apiClient.get<ThreadDetailOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}`,
    )
    return data
  },

  async updateThread(
    workspaceId: string,
    threadId: string,
    payload: ThreadUpdateRequest,
  ): Promise<ThreadOut> {
    const { data } = await apiClient.patch<ThreadOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}`,
      payload,
    )
    return data
  },

  async createTurn(
    workspaceId: string,
    threadId: string,
    payload: TurnCreate,
  ): Promise<TurnOut> {
    const { data } = await apiClient.post<TurnOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns`,
      payload,
    )
    return data
  },

  async streamTurn(
    workspaceId: string,
    threadId: string,
    payload: TurnCreate,
    callbacks: { onEvent: (ev: TurnSseEvent) => void },
    signal?: AbortSignal,
  ): Promise<void> {
    await postTurnStream(
      `/api/v1/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns/stream`,
      payload,
      callbacks,
      signal,
    )
  },

  async resumeTurn(
    workspaceId: string,
    threadId: string,
    turnId: string,
    callbacks: { onEvent: (ev: TurnSseEvent) => void },
    signal?: AbortSignal,
  ): Promise<void> {
    await postTurnStream(
      `/api/v1/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns/${encodeURIComponent(turnId)}/resume/stream`,
      undefined,
      callbacks,
      signal,
    )
  },

  async attachTurnStream(
    workspaceId: string,
    threadId: string,
    turnId: string,
    callbacks: { onEvent: (ev: TurnSseEvent) => void },
    signal?: AbortSignal,
  ): Promise<{ attached: boolean }> {
    return getTurnStream(
      `/api/v1/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns/${encodeURIComponent(turnId)}/stream`,
      callbacks,
      signal,
    )
  },

  async cancelTurn(
    workspaceId: string,
    threadId: string,
    turnId: string,
  ): Promise<TurnOut> {
    const { data } = await apiClient.post<TurnOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns/${encodeURIComponent(turnId)}/cancel`,
    )
    return data
  },

  async upsertBookmark(
    workspaceId: string,
    threadId: string,
    turnId: string,
    payload: BookmarkCreate,
  ): Promise<BookmarkOut> {
    const { data } = await apiClient.put<BookmarkOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns/${encodeURIComponent(turnId)}/bookmark`,
      payload,
    )
    return data
  },

  async deleteBookmark(
    workspaceId: string,
    threadId: string,
    turnId: string,
  ): Promise<void> {
    await apiClient.delete(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns/${encodeURIComponent(turnId)}/bookmark`,
    )
  },

  async upsertFeedback(
    workspaceId: string,
    threadId: string,
    turnId: string,
    payload: FeedbackCreate,
  ): Promise<FeedbackOut> {
    const { data } = await apiClient.put<FeedbackOut>(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns/${encodeURIComponent(turnId)}/feedback`,
      payload,
    )
    return data
  },

  async deleteFeedback(
    workspaceId: string,
    threadId: string,
    turnId: string,
  ): Promise<void> {
    await apiClient.delete(
      `/workspaces/${encodeURIComponent(workspaceId)}/threads/${encodeURIComponent(threadId)}/turns/${encodeURIComponent(turnId)}/feedback`,
    )
  },
}


