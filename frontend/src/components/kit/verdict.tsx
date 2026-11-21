import { CircleCheck, CircleDashed, CircleMinus, CircleSlash } from "lucide-react"

import type { Verdict as VerdictValue } from "@/lib/study"

const STYLE: Record<VerdictValue, { icon: typeof CircleCheck; className: string }> = {
  supported: { icon: CircleCheck, className: "border-good/40 bg-good-soft text-good" },
  "partly supported": { icon: CircleMinus, className: "border-warn/40 bg-warn-soft text-warn" },
  "not supported": { icon: CircleSlash, className: "border-bad/40 bg-bad-soft text-bad" },
  "not evaluable": { icon: CircleDashed, className: "border-rule-2 bg-paper-2 text-faint" },
}

interface VerdictProps {
  value: VerdictValue
}

/** Hypothesis verdict: status colour + icon + words, never colour alone. */
export function Verdict({ value }: VerdictProps) {
  const { icon: Icon, className } = STYLE[value]
  return (
    <span className={`inline-flex h-7 items-center gap-2 rounded-full border px-3 text-sm font-medium whitespace-nowrap ${className}`}>
      <Icon aria-hidden className="size-3.5" />
      {value.charAt(0).toUpperCase() + value.slice(1)}
    </span>
  )
}
