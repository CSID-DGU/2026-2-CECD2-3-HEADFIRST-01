import type { ReactNode } from 'react'
import { Check, LoaderCircle, Workflow } from 'lucide-react'
import { Card } from '@/components/common/Card'
import { INTENT_MAP } from '@/constants/ontology'
import type { PendingTurn } from '@/hooks/useDialog'
import type { Turn } from '@/types/dialog'
import { formatFrameValue } from '@/utils/dialogState'
import { verdictOf } from '@/utils/verdict'

type Props = {
  lastTurn: Turn | undefined
  pending: PendingTurn | null
  className?: string
}

type StepState = 'done' | 'active' | 'waiting' | 'skipped'

/**
 * 가장 최근 응답이 시스템을 어떻게 통과했는지 단계별로 보여준다.
 * ① 음성 인식(STT) → ② 의도·정보 분류(LLM) → ③ 판단(접수 / 미접수)
 *
 * 서버가 STT와 분류를 한 요청에서 처리하므로, 보내는 중에는 단계를 정확히 나눌 수 없다.
 * 진행 표시는 프론트가 아는 단계(useDialog 의 stage)만 따르고, 단계별 시간은 응답이 온 뒤에 채운다.
 */
export function ProcessCard({ lastTurn, pending, className }: Props) {
  return (
    <Card
      className={`flex flex-col ${className ?? ''}`}
      title="처리 과정"
      icon={<Workflow className="size-4" />}
      actions={
        <span className="text-xs font-medium text-slate-500">
          {pending ? '처리 중' : lastTurn ? `${lastTurn.index}번째 응답` : ''}
        </span>
      }
    >
      {/* 카드가 남는 높이만큼 늘어나므로, 단계 사이를 선으로 이어 높이를 고르게 채운다 */}
      <div className="flex min-h-0 flex-1 flex-col">
        {pending ? (
          <PendingSteps pending={pending} />
        ) : lastTurn ? (
          <DoneSteps turn={lastTurn} />
        ) : (
          <div className="flex flex-1 items-center">
            <p className="text-sm leading-relaxed text-slate-400">
              민원인이 답하면 그 답변이 음성 인식부터 접수 판단까지 거친 과정이 여기에 표시됩니다.
            </p>
          </div>
        )}
      </div>
    </Card>
  )
}

function PendingSteps({ pending }: { pending: PendingTurn }) {
  const voice = pending.input === 'voice'
  const sttActive = voice && (pending.stage === 'upload' || pending.stage === 'stt')

  return (
    <ol className="flex flex-1 flex-col">
      <Step n={1} title="음성 인식" state={voice ? (sttActive ? 'active' : 'done') : 'skipped'}>
        {!voice && <Detail>텍스트 입력이라 건너뜀</Detail>}
      </Step>
      <Step n={2} title="의도·정보 분류" state={sttActive ? 'waiting' : 'active'} />
      <Step n={3} title="판단" state="waiting" last />
    </ol>
  )
}

function DoneSteps({ turn }: { turn: Turn }) {
  const voice = turn.input === 'voice'
  const verdict = verdictOf(turn)
  const askedLabel = turn.askedIntent ? INTENT_MAP[turn.askedIntent].label : null
  const { stt, inference, total } = turn.latencyMs ?? {}

  return (
    <>
      <ol className="flex flex-1 flex-col">
        <Step n={1} title="음성 인식" state={voice ? 'done' : 'skipped'} ms={voice ? stt : undefined}>
          {voice ? (
            <>
              {turn.sttEngine && <p className="truncate text-[11px] text-slate-400">{turn.sttEngine}</p>}
              <Detail>“{turn.transcript || '(말소리 없음)'}”</Detail>
            </>
          ) : (
            <Detail>텍스트 입력이라 건너뜀</Detail>
          )}
        </Step>

        <Step n={2} title="의도·정보 분류" state="done" ms={inference}>
          {turn.frames.length === 0 ? (
            <Detail>분류 결과 없음</Detail>
          ) : (
            <ul className="mt-1 space-y-1">
              {turn.frames.map((f, i) => (
                <li key={`${f.intent}-${i}`} className="flex items-center gap-1.5 text-xs">
                  <span className="shrink-0 text-slate-500">{INTENT_MAP[f.intent].label}</span>
                  <span
                    className={[
                      'shrink-0 rounded px-1 py-px text-[10px] font-semibold uppercase',
                      f.action === 'inform' ? 'bg-brand-100 text-brand-700' : 'bg-amber-100 text-amber-700',
                    ].join(' ')}
                  >
                    {f.action}
                  </span>
                  <span className="truncate font-semibold text-slate-900">
                    {f.action === 'inform' ? formatFrameValue(f.intent, f.value) : '특정 불가'}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Step>

        <Step n={3} title="판단" state="done" last>
          {verdict && askedLabel && (
            <p className="mt-0.5 text-xs">
              <span className="text-slate-500">{askedLabel} → </span>
              <span className={verdict === 'accept' ? 'font-semibold text-brand-700' : 'font-semibold text-amber-700'}>
                {verdict === 'accept' ? '접수' : '미접수'}
              </span>
            </p>
          )}
        </Step>
      </ol>

      {total != null && (
        <p className="mt-4 border-t border-slate-100 pt-3 text-right text-xs text-slate-500 tabular-nums">
          전체 {total.toLocaleString()} ms
        </p>
      )}
    </>
  )
}

type StepProps = {
  n: number
  title: string
  state: StepState
  ms?: number
  /** 마지막 단계는 아래로 잇는 선이 없고 늘어나지 않음 */
  last?: boolean
  children?: ReactNode
}

function Step({ n, title, state, ms, last = false, children }: StepProps) {
  return (
    <li className={['flex gap-3', last ? '' : 'flex-1'].join(' ')}>
      <div className="flex flex-col items-center">
        <span
          className={[
            'grid size-6 shrink-0 place-items-center rounded-full text-[11px] font-semibold',
            state === 'done' && 'bg-brand-600 text-white',
            state === 'active' && 'bg-brand-100 text-brand-700',
            (state === 'waiting' || state === 'skipped') && 'bg-slate-100 text-slate-400',
          ]
            .filter(Boolean)
            .join(' ')}
        >
          {state === 'done' ? (
            <Check className="size-3.5" />
          ) : state === 'active' ? (
            <LoaderCircle className="size-3.5 animate-spin" />
          ) : (
            n
          )}
        </span>
        {!last && <span className={['my-1 w-px flex-1', state === 'done' ? 'bg-brand-200' : 'bg-slate-200'].join(' ')} />}
      </div>
      <div className={['min-w-0 flex-1', last ? '' : 'pb-4'].join(' ')}>
        <div className="flex items-baseline justify-between gap-2">
          <p className={['text-sm font-medium', state === 'skipped' || state === 'waiting' ? 'text-slate-400' : 'text-slate-800'].join(' ')}>
            {title}
          </p>
          {ms != null && <span className="shrink-0 text-xs text-slate-500 tabular-nums">{ms.toLocaleString()} ms</span>}
        </div>
        {children}
      </div>
    </li>
  )
}

function Detail({ children }: { children: ReactNode }) {
  return <p className="mt-0.5 line-clamp-2 text-xs text-slate-500">{children}</p>
}
