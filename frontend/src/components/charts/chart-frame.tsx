"use client"

import { useId, useState, type ReactNode } from "react"

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

interface ChartFrameProps {
  title: string
  /** One-sentence plain-language reading of the chart (also the text alternative). */
  summary: string
  howToRead: ReactNode
  chart: ReactNode
  table: ReactNode
  legend?: ReactNode
  height?: number
}

/** Every chart: a title, a sentence that says what it shows, a "how to read this" disclosure,
 * and a table view of the same numbers — so nothing depends on colour or on seeing the chart. */
export function ChartFrame({ title, summary, howToRead, chart, table, legend, height = 340 }: ChartFrameProps) {
  const [view, setView] = useState<string[]>(["chart"])
  const id = useId()
  const showTable = view[0] === "table"
  return (
    <figure aria-labelledby={`${id}-t`} aria-describedby={`${id}-s`} className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex max-w-[64ch] flex-col gap-1">
          <h3 id={`${id}-t`} className="text-[length:var(--text-md)] font-semibold">
            {title}
          </h3>
          <p id={`${id}-s`} className="text-sm text-ink-2">
            {summary}
          </p>
        </div>
        <ToggleGroup
          value={view}
          onValueChange={(v: string[]) => v.length && setView(v)}
          aria-label={`${title}: view as`}
          className="rounded-[var(--radius-control)] border border-rule p-0.5"
        >
          <ToggleGroupItem value="chart" className="h-8 px-3 text-sm">
            Chart
          </ToggleGroupItem>
          <ToggleGroupItem value="table" className="h-8 px-3 text-sm">
            Table
          </ToggleGroupItem>
        </ToggleGroup>
      </div>
      {legend}
      <div className="min-w-0" style={{ minHeight: height }}>
        {showTable ? <div className="overflow-x-auto">{table}</div> : chart}
      </div>
      <details className="group text-sm text-ink-2">
        <summary className="w-fit cursor-pointer rounded-[var(--radius-control)] text-signal underline-offset-4 hover:underline">
          How to read this chart
        </summary>
        <div className="mt-2 max-w-[68ch] leading-relaxed">{howToRead}</div>
      </details>
    </figure>
  )
}
