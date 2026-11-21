import { CircleAlert, Inbox } from "lucide-react"
import type { ReactNode } from "react"

import { Skeleton } from "@/components/ui/skeleton"

interface StateProps {
  title: string
  children?: ReactNode
  action?: ReactNode
}

/** Empty screens invite the next step; they never just say "no data". */
export function EmptyState({ title, children, action }: StateProps) {
  return (
    <div className="flex flex-col items-start gap-3 rounded-[var(--radius-panel)] border border-dashed border-rule-2 px-6 py-10">
      <Inbox aria-hidden className="size-5 text-faint" />
      <p className="font-display text-lg font-semibold text-ink">{title}</p>
      {children && <div className="max-w-[56ch] text-sm text-ink-2">{children}</div>}
      {action}
    </div>
  )
}

/** Errors say what happened and what to do next — no apologies, no vagueness. */
export function ErrorState({ title, children, action }: StateProps) {
  return (
    <div role="alert" className="flex flex-col items-start gap-3 rounded-[var(--radius-panel)] border border-bad/40 bg-bad-soft px-6 py-6">
      <p className="flex items-center gap-2 font-medium text-bad">
        <CircleAlert aria-hidden className="size-4" />
        {title}
      </p>
      {children && <div className="max-w-[60ch] text-sm text-ink-2">{children}</div>}
      {action}
    </div>
  )
}

interface ChartSkeletonProps {
  height?: number
  label?: string
}

/** Fixed-height placeholder so charts never shift the layout when they load. */
export function ChartSkeleton({ height = 320, label = "Loading chart" }: ChartSkeletonProps) {
  return (
    <div role="status" aria-label={label} className="flex flex-col gap-3" style={{ height }}>
      <Skeleton className="h-4 w-40" />
      <Skeleton className="w-full flex-1 rounded-[var(--radius-panel)]" />
    </div>
  )
}
