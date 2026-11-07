import type { TurnStatus } from './enums'
import type { ThreadOut } from './workspace'

export interface TurnOut {
  turn_id: string
  thread_id: string
  user_id: string
  investigation_run_id: string | null
  user_query: string
  final_answer: string | null
  status: TurnStatus
  created_at: string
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

