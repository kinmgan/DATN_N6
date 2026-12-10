import type {
  FeedbackReason,
  RatingEnum,
  RunStatus,
  TerminationReason,
  TurnStatus,
} from './enums'
import type { EnrichedEvidenceOut } from './investigation'
import type { ThreadOut } from './workspace'

export type IntentLabel = 'INVESTIGATE' | 'CHITCHAT' | 'OUT_OF_SCOPE'

export type TurnStreamingPhase =
  | 'idle'
  | 'receiving'
  | 'intent_routing'
  | 'run_starting'
  | 'thinking_step_0'
  | 'thinking_step'
  | 'tool_execution'
  | 'force_final_synthesis'
  | 'streaming_answer'
  | 'canceling'

export interface AgentStepLogItem {
  step: number
  phase: string
  tool?: string
  message: string
}

export interface ThreadUpdateRequest {
  title: string
}

export interface BookmarkOut {
  bookmark_id: string
  user_id: string
  turn_id: string
  note: string | null
  created_at: string
}

export interface BookmarkCreate {
  note?: string | null
}

export interface FeedbackOut {
  feedback_id: string
  user_id: string
  turn_id: string
  rating: RatingEnum
  reasons: FeedbackReason[]
  comment: string | null
  created_at: string
}

export interface FeedbackCreate {
  rating: RatingEnum
  reasons?: FeedbackReason[]
  comment?: string | null
}

export interface TurnOut {
  turn_id: string
  thread_id: string
  user_id: string
  investigation_run_id: string | null
  user_query: string
  final_answer: string | null
  status: TurnStatus
  created_at: string
  evidences?: EnrichedEvidenceOut[]
  run_status?: RunStatus | null
  termination_reason?: TerminationReason | null
  iteration_steps?: number | null
  /** Lượt điều tra bị dừng / lỗi / treo còn chạy tiếp được */
  can_resume?: boolean
  bookmark?: BookmarkOut | null
  feedback?: FeedbackOut | null
}

export interface ThreadDetailOut extends ThreadOut {
  turns: TurnOut[]
}

export interface ThreadCreate {
  title?: string | null
  initial_query?: string | null
}

export interface TurnCreate {
  query: string
}

export type TurnSseEvent =
  | {
    type: 'turn_started'
    turn_id: string
    thread_id: string
    user_query: string
    created_at: string
  }
  | {
    type: 'status'
    phase: string
    message: string
  }
  | {
    type: 'intent_decided'
    intent: IntentLabel
    confidence: number
  }
  | {
    type: 'run_started'
    run_id: string
    message?: string
  }
  | {
    type: 'step'
    step: number
    phase?: string
    tool?: string
    message?: string
  }
  | {
    type: 'token'
    delta: string
  }
  | {
    type: 'final'
    turn: TurnOut
    run_id: string | null
    termination: TerminationReason | null
  }
  | {
    type: 'canceled'
    turn_id: string
    run_id: string | null
    message: string
  }
  | {
    type: 'error'
    message: string
  }


