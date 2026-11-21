import { seriesVar } from "@/lib/study"

export interface BarItem {
  id: string
  value: number
  lo?: number | null
  hi?: number | null
  note?: string
}

interface BarListProps {
  items: BarItem[]
  max?: number
  min?: number
  format: (v: number) => string
  colour?: (id: string) => string
  label: string
}

/** Horizontal bars in HTML: name, bar (series colour), exact value — readable without the bar. */
export function BarList({ items, max, min = 0, format, colour = seriesVar, label }: BarListProps) {
  const top = max ?? Math.max(...items.map((i) => i.hi ?? i.value))
  const pct = (v: number) => `${Math.max(0, Math.min(100, ((v - min) / (top - min || 1)) * 100))}%`
  return (
    <ul aria-label={label} className="flex flex-col gap-2">
      {items.map((it) => (
        <li key={it.id} className="grid grid-cols-[7.5rem_minmax(0,1fr)_4.5rem] items-center gap-3 text-sm">
          <span className="truncate text-ink-2" title={it.id}>
            {it.id}
          </span>
          <span className="relative h-5 rounded-[3px] bg-paper-2" aria-hidden>
            <span className="absolute inset-y-0 left-0 rounded-[3px]" style={{ width: pct(it.value), background: colour(it.id) }} />
            {it.lo != null && it.hi != null && (
              <span
                className="absolute top-1/2 h-px bg-ink"
                style={{ left: pct(it.lo), width: `calc(${pct(it.hi)} - ${pct(it.lo)})` }}
              />
            )}
          </span>
          <span className="text-right font-mono text-ink tnum">{format(it.value)}</span>
        </li>
      ))}
    </ul>
  )
}
