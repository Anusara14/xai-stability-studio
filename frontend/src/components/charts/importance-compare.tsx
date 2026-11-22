interface ImportanceCompareProps {
  features: string[]
  baseline: number[]
  degraded: number[]
  degradedLabel: string
  top?: number
}

/** Baseline vs degraded importance for the most important features, side by side with exact values.
 * Baseline is a solid bar, degraded a hatched bar — the difference never relies on colour. */
export function ImportanceCompare({ features, baseline, degraded, degradedLabel, top = 10 }: ImportanceCompareProps) {
  const order = features
    .map((f, i) => ({ f, b: baseline[i] ?? 0, d: degraded[i] ?? 0 }))
    .sort((x, y) => Math.max(y.b, y.d) - Math.max(x.b, x.d))
    .slice(0, top)
  const max = Math.max(...order.map((o) => Math.max(o.b, o.d)), 1e-9)
  const rankB = new Map([...order].sort((x, y) => y.b - x.b).map((o, i) => [o.f, i + 1]))
  const rankD = new Map([...order].sort((x, y) => y.d - x.d).map((o, i) => [o.f, i + 1]))
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-4 text-xs text-ink-2">
        <span className="flex items-center gap-2">
          <span aria-hidden className="h-3 w-5 rounded-[2px] bg-signal" /> Clean baseline
        </span>
        <span className="flex items-center gap-2">
          <span
            aria-hidden
            className="h-3 w-5 rounded-[2px] border border-ink-2 bg-[repeating-linear-gradient(45deg,var(--color-ink-2)_0_2px,transparent_2px_5px)]"
          />
          {degradedLabel}
        </span>
      </div>
      <table className="w-full text-sm">
        <caption className="sr-only">Feature importance, clean baseline vs {degradedLabel}</caption>
        <thead className="sr-only">
          <tr>
            <th scope="col">Feature</th>
            <th scope="col">Importance</th>
            <th scope="col">Baseline share and rank</th>
            <th scope="col">Degraded share and rank</th>
          </tr>
        </thead>
        <tbody>
          {order.map((o) => {
            const moved = rankB.get(o.f) !== rankD.get(o.f)
            return (
              <tr key={o.f} className="border-b border-rule last:border-0">
                <th scope="row" className="w-[9rem] truncate py-2 pr-3 text-left font-normal text-ink-2" title={o.f}>
                  {o.f}
                </th>
                <td className="py-2" aria-hidden>
                  <div className="flex flex-col gap-1">
                    <span className="block h-2.5 rounded-[2px] bg-signal" style={{ width: `${(o.b / max) * 100}%` }} />
                    <span
                      className="block h-2.5 rounded-[2px] border border-ink-2 bg-[repeating-linear-gradient(45deg,var(--color-ink-2)_0_2px,transparent_2px_5px)]"
                      style={{ width: `${(o.d / max) * 100}%` }}
                    />
                  </div>
                </td>
                <td className="tnum w-[6.5rem] py-2 pl-3 text-right font-mono text-xs text-ink">
                  {(o.b * 100).toFixed(1)}%, #{rankB.get(o.f)}
                </td>
                <td className={`tnum w-[6.5rem] py-2 pl-2 text-right font-mono text-xs ${moved ? "font-medium text-ink" : "text-faint"}`}>
                  {(o.d * 100).toFixed(1)}%, #{rankD.get(o.f)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
