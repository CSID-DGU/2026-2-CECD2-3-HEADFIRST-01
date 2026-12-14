import { ClipboardList } from 'lucide-react'
import { Card } from '@/components/common/Card'
import { INTENTS } from '@/constants/ontology'
import type { DialogSlots, IntentKey, Turn } from '@/types/dialog'
import { countFilled } from '@/utils/dialogState'
import { SlotRow } from './SlotRow'

type Props = {
  slots: DialogSlots
  askingIntent: IntentKey | null
  lastTurn: Turn | undefined
  className?: string
}

/** 지금까지 받은 접수 정보 (턴마다 누적·정정) */
export function StatePanel({ slots, askingIntent, lastTurn, className }: Props) {
  const filled = countFilled(slots)
  const changed = new Set(lastTurn?.changes.map((c) => c.intent))

  return (
    <Card
      className={`flex flex-col ${className ?? ''}`}
      title="접수 상태"
      icon={<ClipboardList className="size-4" />}
      actions={
        <span className="text-xs font-medium tabular-nums text-slate-500">
          {filled} / {INTENTS.length}
        </span>
      }
    >
      <div className="-mt-1 mb-3 h-1.5 overflow-hidden rounded-full bg-slate-100">
        <div
          className="h-full rounded-full bg-brand-600 transition-[width] duration-500"
          style={{ width: `${(filled / INTENTS.length) * 100}%` }}
        />
      </div>
      {/* 카드가 늘어나면 항목들이 남는 높이를 고르게 나눠 갖는다 */}
      <ul className="-mx-3 flex flex-1 flex-col gap-0.5 *:flex-1">
        {INTENTS.map((def) => (
          <SlotRow
            key={def.key}
            def={def}
            slot={slots[def.key]}
            asking={askingIntent === def.key}
            justChanged={changed.has(def.key)}
          />
        ))}
      </ul>
    </Card>
  )
}
