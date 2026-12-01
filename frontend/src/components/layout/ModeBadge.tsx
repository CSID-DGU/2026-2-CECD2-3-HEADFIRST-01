import { config } from '@/config'

/**
 * Mock 모드일 때만 표시한다 (실제 API 연결 상태에서는 아무것도 보이지 않음).
 * 시연 중 실수로 Mock 으로 켜져 있으면 바로 알아챌 수 있게 하기 위함.
 */
export function ModeBadge() {
  if (!config.useMock) return null
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-accent-100 px-2.5 py-1 text-xs font-medium text-accent-600">
      <span className="size-1.5 rounded-full bg-accent-600" />
      Mock 모드
    </span>
  )
}
