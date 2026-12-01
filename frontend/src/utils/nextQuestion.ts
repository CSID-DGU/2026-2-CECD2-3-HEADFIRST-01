import type { IntentKey } from '@/types/dialog'

/**
 * 다음에 AI가 할 일. 실제 질문 순서는 서버(backend/session.py next_slot)가 정한다.
 * 팀 결정(10/16): uncertain 이면 같은 항목을 다시 묻지 않고 다음 질문으로 넘어간다.
 */
export type NextStep =
  | { type: 'ask'; intent: IntentKey; question: string; retry: boolean }
  | { type: 'done'; reason: 'complete' | 'no_consent' }
