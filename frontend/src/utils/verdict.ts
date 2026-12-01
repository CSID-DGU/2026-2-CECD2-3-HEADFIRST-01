import type { Turn } from '@/types/dialog'

/** 한 턴의 판단 결과 */
export type Verdict = 'accept' | 'missed'

/**
 * 이번 턴의 판단
 * - 물은 항목에 값을 받았으면(inform) 접수
 * - 물은 항목이 uncertain 이거나 분류 결과에 없으면 미접수
 *   (팀 결정 12/1: uncertain 이면 같은 항목을 다시 묻지 않고 다음 질문으로 넘어간다)
 */
export function verdictOf(turn: Turn): Verdict | null {
  if (turn.askedIntent === null) return null
  const asked = turn.frames.find((f) => f.intent === turn.askedIntent)
  return asked?.action === 'inform' ? 'accept' : 'missed'
}
