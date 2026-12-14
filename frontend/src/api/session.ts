import { config } from '@/config'
import { INTENT_MAP } from '@/constants/ontology'
import type { PipelineStage } from '@/types/dialog'
import type { Frame, SessionDetail, SessionSnapshot, TurnResult } from '@/types/api'
import { apiRequest, jsonBody } from './client'
import * as mock from './mockSession'

/** 한 턴의 민원인 입력 */
export type TurnInput = { kind: 'text'; text: string } | { kind: 'voice'; audio: File }

export type RequestOptions = { signal?: AbortSignal }

export type SendTurnOptions = RequestOptions & {
  /** 처리 단계가 바뀔 때마다 호출 (진행 표시용) */
  onStage?: (stage: PipelineStage) => void
}

/** 음성 턴: Mock 모드와 API 모드 모두 지원 */
export const supportsVoice = true

const sessionPath = (id: string) => `/api/sessions/${encodeURIComponent(id)}`

/** 대화 시작: POST /api/sessions */
export async function createSession(opts: RequestOptions = {}): Promise<SessionSnapshot> {
  if (config.useMock) return mock.createSession(opts)
  return apiRequest<SessionSnapshot>('/api/sessions', { method: 'POST', signal: opts.signal })
}

/** 대화 상태 조회: GET /api/sessions/{sessionId} */
export async function getSession(sessionId: string, opts: RequestOptions = {}): Promise<SessionDetail> {
  const res = config.useMock
    ? await mock.getSession(sessionId, opts)
    : await apiRequest<SessionDetail>(sessionPath(sessionId), { signal: opts.signal })
  return {
    ...res,
    turns: (Array.isArray(res.turns) ? res.turns : []).map((t) => ({ ...t, frames: normalizeFrames(t.frames) })),
  }
}

/**
 * 한 턴 보내기
 * - 텍스트: POST /api/sessions/{sessionId}/turns/text
 * - 음성: POST /api/sessions/{sessionId}/turns (multipart, 필드명 audio) → 서버에서 STT 후 같은 방식으로 분류
 */
export async function sendTurn(
  sessionId: string,
  input: TurnInput,
  options: SendTurnOptions = {},
): Promise<TurnResult> {
  if (config.useMock) return normalizeTurn(await mock.sendTurn(sessionId, input, options))

  if (input.kind === 'voice') {
    const form = new FormData()
    form.append('audio', input.audio, input.audio.name)
    // 서버는 STT와 분류를 한 요청에서 처리하므로 단계를 나눠 받을 수 없다. 업로드가 시작되면 '텍스트 변환'으로 표시
    options.onStage?.('stt')
    // Content-Type 은 브라우저가 boundary 와 함께 붙이므로 직접 넣지 않는다
    const res = await apiRequest<TurnResult>(`${sessionPath(sessionId)}/turns`, {
      method: 'POST',
      body: form,
      signal: options.signal,
    })
    return normalizeTurn(res)
  }

  options.onStage?.('inference')
  const res = await apiRequest<TurnResult>(
    `${sessionPath(sessionId)}/turns/text`,
    jsonBody({ text: input.text }, { signal: options.signal }),
  )
  return normalizeTurn(res)
}

/* ---------- 응답 방어 ---------- */

function isFrame(f: unknown): f is Frame {
  if (typeof f !== 'object' || f === null) return false
  const { slot, action } = f as { slot?: unknown; action?: unknown }
  return typeof slot === 'string' && slot in INTENT_MAP && (action === 'inform' || action === 'uncertain')
}

/** 모르는 슬롯·액션은 버리고 uncertain 값은 null로 맞춘다 */
function normalizeFrames(frames: unknown): Frame[] {
  if (!Array.isArray(frames)) return []
  return frames
    .filter(isFrame)
    .map((f) => ({ slot: f.slot, action: f.action, value: f.action === 'uncertain' ? null : (f.value ?? null) }))
}

function normalizeTurn(res: TurnResult): TurnResult {
  return { ...res, transcript: res.transcript ?? '', frames: normalizeFrames(res.frames) }
}