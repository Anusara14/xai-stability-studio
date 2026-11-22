"use client"

import { seriesVar } from "@/lib/study"

export const DASH: Record<string, string | undefined> = {
  "LR-coef": undefined,
  "DT-imp": undefined,
  EBM: undefined,
  "RF-SHAP": "6 4",
  "XGB-SHAP": "6 4",
  "RF-LIME": "2 3",
  "XGB-LIME": "2 3",
}

interface SeriesLegendProps {
  ids: string[]
  hidden: Set<string>
  onToggle: (id: string) => void
}

/** Toggleable legend: each entry shows the series' colour AND line style, and its name in text. */
export function SeriesLegend({ ids, hidden, onToggle }: SeriesLegendProps) {
  return (
    <ul aria-label="Series (press to show or hide)" className="flex flex-wrap gap-x-1 gap-y-1">
      {ids.map((id) => {
        const off = hidden.has(id)
        return (
          <li key={id}>
            <button
              type="button"
              aria-pressed={!off}
              onClick={() => onToggle(id)}
              className={[
                "inline-flex h-8 items-center gap-2 rounded-[var(--radius-control)] px-3 text-sm whitespace-nowrap",
                "transition-[background-color,color,opacity] duration-[var(--dur-micro)] hover:bg-paper-3",
                off ? "text-faint line-through decoration-1 opacity-60" : "text-ink",
              ].join(" ")}
            >
              <svg aria-hidden width="22" height="8" viewBox="0 0 22 8">
                <line
                  x1="1"
                  y1="4"
                  x2="21"
                  y2="4"
                  style={{ stroke: seriesVar(id) }}
                  strokeWidth="2.5"
                  strokeDasharray={DASH[id]}
                  strokeLinecap="round"
                />
              </svg>
              {id}
            </button>
          </li>
        )
      })}
    </ul>
  )
}
