/**
 * Ánh xạ 1-1 với backend/app/core/enums.py
 * Chỉ dùng union types thuần (zero runtime footprint) để tương thích hoàn toàn với erasableSyntaxOnly.
 */

export type UserRole = 'ADMIN' | 'ANALYST'

export type ApplicationStatus = 'ONBOARDED' | 'IN_PROCESSING' | 'CLOSED'

export type WorkspaceStatus = 'CREATED' | 'READY' | 'CLOSED'

export type AssignmentStatus = 'ASSIGNED' | 'REVOKED' | 'SUSPENDED'

export type SourceSystemStatus = 'HEALTHY' | 'UNAVAILABLE' | 'MAINTENANCE'

export type DocumentProcessingStatus =
  | 'PENDING'
  | 'TEXT_EXTRACTED'
  | 'INDEXED'
  | 'FAILED'

export type TurnStatus =
  | 'RECEIVED'
  | 'PROCESSING'
  | 'COMPLETED'
  | 'OUT_OF_SCOPE'
  | 'CANCELED'
  | 'FAILED'

export type RunStatus = 'RUNNING' | 'COMPLETED' | 'FAILED' | 'CANCELED'

export type TerminationReason =
  | 'GOAL_REACHED'
  | 'ANSWERED_FROM_CONTEXT'
  | 'MAX_STEPS_EXCEEDED'
  | 'USER_ABORTED'
  | 'TIMEOUT'
  | 'EXTERNAL_SOURCE_ERROR'
  | 'INSUFFICIENT_EVIDENCE'
  | 'SYSTEM_CRASH'

export type RatingEnum = 'GOOD' | 'BAD'

export type FeedbackReason =
  | 'WRONG_CITATION'
  | 'HALLUCINATED_EVIDENCE'
  | 'MISSING_EVIDENCE'
  | 'OUTDATED_SOURCE'
  | 'CALCULATION_ERROR'
  | 'WRONG_SCOPE_AGGREGATION'
  | 'UNJUSTIFIED_REASONING'
  | 'POLICY_VIOLATION'
  | 'CONTRADICTORY_CONCLUSION'
  | 'OTHER'

