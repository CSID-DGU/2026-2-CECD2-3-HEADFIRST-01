import { useState } from 'react'
import { Braces, Keyboard, Mic, Send, SkipForward } from 'lucide-react'
import type { Turn } from '@/types/dialog'
import { AudioReplayButton } from './AudioReplayButton'
import { FrameChips } from './FrameChips'

/**
 * 이번 턴의 판단
 * - 물은 항목에 값을 받았으면(inform) 접수
 * - 물은 항목이 uncertain 이거나 분류 결과에 없으면 미접수
 *   (팀 결정 10/16: uncertain 이면 같은 항목을 다시 묻지 않고 다음 질문으로 넘어간다)
 */
function verdictOf(turn: Turn): 'accept' | 'missed' | null {
  if (turn.askedIntent === null) return null
  const asked = turn.frames.find((f) => f.intent === turn.askedIntent)
  return asked?.action === 'inform' ? 'accept' : 'missed'
}

/** 서버·모델 출력과 같은 키 이름(slot/action/value)으로 보여 준다 */
function toServerJson(turn: Turn) {
  return {
    requestedSlot: turn.askedIntent,
    transcript: turn.transcript,
    frames: turn.frames.map((f) => ({ slot: f.intent, action: f.action, value: f.value })),
  }
}

/** 민원인 말풍선 (오른쪽) + 이번 턴 분류 결과 */
export function UserBubble({ turn }: { turn: Turn }) {
  const [showJson, setShowJson] = useState(false)
  const InputIcon = turn.input === 'voice' ? Mic : Keyboard
  const verdict = verdictOf(turn)
  const { stt, inference, total } = turn.latencyMs ?? {}

  return (
    <div className="flex flex-col items-end gap-1.5">
      <p className="flex items-center gap-1.5 text-xs text-slate-400">
        <InputIcon className="size-3" />
        민원인 · {turn.index}번째 응답
        {turn.audioUrl && <AudioReplayButton src={turn.audioUrl} />}
        {verdict === 'accept' && (
          <span className="inline-flex items-center gap-0.5 rounded bg-brand-100 px-1.5 py-px text-[11px] font-semibold text-brand-700">
            <Send className="size-3" />
            접수
          </span>
        )}
        {verdict === 'missed' && (
          <span className="inline-flex items-center gap-0.5 rounded bg-amber-100 px-1.5 py-px text-[11px] font-semibold text-amber-700">
            <SkipForward className="size-3" />
            미접수
          </span>
        )}
      </p>
      <div className="max-w-[85%] rounded-2xl rounded-tr-md bg-brand-700 px-4 py-2.5 text-[15px] leading-relaxed text-white">
        {turn.transcript || <span className="opacity-70">(말소리 없음)</span>}
      </div>

      <div className="flex max-w-[92%] flex-col items-end gap-1">
        <FrameChips frames={turn.frames} askedIntent={turn.askedIntent} changes={turn.changes} />
        <div className="flex items-center gap-2 text-[11px] text-slate-400 tabular-nums">
          {stt != null && <span>STT {stt} ms</span>}
          {inference != null && <span>모델 {inference} ms</span>}
          {total != null && <span>전체 {total} ms</span>}
          {turn.sttEngine && <span>({turn.sttEngine})</span>}
          <button
            type="button"
            onClick={() => setShowJson((v) => !v)}
            className="inline-flex items-center gap-0.5 rounded px-1 hover:bg-slate-100 hover:text-slate-600"
          >
            <Braces className="size-3" />
            {showJson ? '닫기' : 'JSON'}
          </button>
        </div>
        {showJson && (
          <pre className="max-h-60 w-full overflow-auto rounded-lg bg-slate-900 p-3 text-left text-[11px] leading-relaxed text-slate-100">
            {JSON.stringify(toServerJson(turn), null, 2)}
          </pre>
        )}
      </div>
    </div>
  )
}
