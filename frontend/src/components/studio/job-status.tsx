import { CircleAlert, CircleCheck, CircleSlash, Clock, LoaderCircle } from "lucide-react"

import type { JobStatus } from "@/lib/api"

const MAP: Record<JobStatus, { label: string; icon: typeof Clock; cls: string; spin?: boolean }> = {
  queued: { label: "Queued", icon: Clock, cls: "border-rule-2 bg-paper-2 text-ink-2" },
  running: { label: "Running", icon: LoaderCircle, cls: "border-signal/40 bg-signal-soft text-signal", spin: true },
  cancelling: { label: "Stopping", icon: LoaderCircle, cls: "border-warn/40 bg-warn-soft text-warn", spin: true },
  cancelled: { label: "Cancelled", icon: CircleSlash, cls: "border-rule-2 bg-paper-2 text-faint" },
  done: { label: "Done", icon: CircleCheck, cls: "border-good/40 bg-good-soft text-good" },
  failed: { label: "Failed", icon: CircleAlert, cls: "border-bad/40 bg-bad-soft text-bad" },
}

/** Job state: icon + word, never colour alone. */
export function JobStatusChip({ status }: { status: JobStatus }) {
  const { label, icon: Icon, cls, spin } = MAP[status]
  return (
    <span className={`inline-flex h-7 items-center gap-2 rounded-full border px-3 text-sm font-medium whitespace-nowrap ${cls}`}>
      <Icon aria-hidden className={`size-3.5 ${spin ? "animate-spin" : ""}`} />
      {label}
    </span>
  )
}
