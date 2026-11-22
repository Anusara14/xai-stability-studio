interface HeatmapProps {
  rows: string[]
  cols: string[]
  values: (number | null)[][]
  colLabel?: (c: string) => string
  format?: (v: number) => string
  caption: string
}

/** Sequential one-hue heatmap as a real table: every cell carries its number, colour only reinforces it. */
export function Heatmap({ rows, cols, values, colLabel = (c) => c, format = (v) => v.toFixed(2), caption }: HeatmapProps) {
  const flat = values.flat().filter((v): v is number => v !== null)
  const lo = Math.min(...flat)
  const hi = Math.max(...flat)
  const t = (v: number) => (hi > lo ? (v - lo) / (hi - lo) : 1)
  return (
    <table className="w-full min-w-[40rem] border-separate border-spacing-0.5 text-sm">
      <caption className="sr-only">{caption}</caption>
      <thead>
        <tr>
          <th scope="col" className="pr-2 text-left font-medium text-ink">
            Configuration
          </th>
          {cols.map((c) => (
            <th key={c} scope="col" className="px-1 pb-1 text-center text-xs font-normal whitespace-nowrap text-faint">
              {colLabel(c)}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={r}>
            <th scope="row" className="pr-2 text-left font-normal whitespace-nowrap text-ink-2">
              {r}
            </th>
            {cols.map((c, j) => {
              const v = values[i]?.[j]
              if (v == null)
                return (
                  <td key={c} className="rounded-[3px] bg-paper-2 text-center text-faint">
                    –
                  </td>
                )
              const k = t(v)
              return (
                <td
                  key={c}
                  className="h-9 rounded-[3px] text-center font-mono text-xs"
                  // The ramp stops at 56% of seq-1: past that no single text colour keeps 4.5:1 in
                  // both themes, and flipping text colour mid-ramp leaves a band where neither does.
                  style={{
                    background: `color-mix(in oklch, var(--seq-1) ${Math.round(k * 56)}%, var(--seq-0))`,
                    color: "var(--color-ink)",
                  }}
                >
                  {format(v)}
                </td>
              )
            })}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
