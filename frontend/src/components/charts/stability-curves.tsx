"use client"

import { useMemo, useState } from "react"
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { fmt, seriesVar, type CurveSeries } from "@/lib/study"
import { useTokens } from "@/lib/use-tokens"

import { ChartFrame } from "./chart-frame"
import { DASH, SeriesLegend } from "./legend"

interface StabilityCurvesProps {
  series: CurveSeries[]
  title: string
  summary: string
  xLabel: string
  yLabel?: string
  howToRead: React.ReactNode
  domain?: [number, number]
  format?: (x: number) => string
  height?: number
}

interface Row {
  level: number
  [cfg: string]: number | null
}

/** Mean value per degradation level, one line per configuration (colour + dash + name). */
export function StabilityCurves({
  series,
  title,
  summary,
  xLabel,
  yLabel = "Spearman ρ vs clean baseline",
  howToRead,
  domain,
  format = fmt.rho,
  height = 340,
}: StabilityCurvesProps) {
  const [hidden, setHidden] = useState<Set<string>>(new Set())
  const token = useTokens()
  const AXIS = { fontSize: 12, fill: token("--color-faint") }
  const lo = Math.min(...series.flatMap((s) => s.points.map((p) => p.mean ?? 1)))
  const yDomain: [number, number] = domain ?? [Math.max(0, Math.floor((lo - 0.05) * 20) / 20), 1]
  const ids = series.map((s) => s.id)
  const levels = useMemo(() => [...new Set(series.flatMap((s) => s.points.map((p) => p.level)))].sort((a, b) => a - b), [series])
  const rows = useMemo<Row[]>(
    () =>
      levels.map((level) => {
        const row: Row = { level }
        for (const s of series) row[s.id] = s.points.find((p) => p.level === level)?.mean ?? null
        return row
      }),
    [levels, series],
  )
  const ci = (id: string, level: number) => series.find((s) => s.id === id)?.points.find((p) => p.level === level)

  function toggle(id: string): void {
    setHidden((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const chart = (
    <div style={{ height }} className="min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 28, left: 8 }}>
          <CartesianGrid stroke={token("--color-rule")} vertical={false} />
          <XAxis
            dataKey="level"
            type="number"
            domain={[0, "dataMax"]}
            ticks={levels}
            tick={AXIS}
            tickLine={false}
            axisLine={{ stroke: token("--color-rule-2") }}
            label={{ value: xLabel, position: "insideBottom", offset: -18, ...AXIS }}
          />
          <YAxis
            domain={yDomain}
            tick={AXIS}
            tickLine={false}
            axisLine={false}
            width={52}
            tickFormatter={(v: number) => v.toFixed(2)}
            label={{ value: yLabel, angle: -90, position: "insideLeft", offset: 0, style: { ...AXIS, textAnchor: "middle" } }}
          />
          <Tooltip
            cursor={{ stroke: token("--color-rule-2") }}
            content={({ active, label, payload }) => {
              if (!active || !payload?.length) return null
              const lv = Number(label)
              const items = [...payload].sort((a, b) => Number(b.value) - Number(a.value))
              return (
                <div className="rounded-[var(--radius-control)] border border-rule bg-paper px-3 py-2 text-xs shadow-[var(--shadow-pop)]">
                  <p className="mb-1 font-medium text-ink">
                    {xLabel.replace(/\s*\(.*\)/, "")}: {lv}%
                  </p>
                  <table className="tnum">
                    <tbody>
                      {items.map((it) => {
                        const p = ci(String(it.dataKey), lv)
                        return (
                          <tr key={String(it.dataKey)}>
                            <td className="pr-3 text-ink-2">
                              <span
                                aria-hidden
                                className="mr-1.5 inline-block h-0.5 w-3 align-middle"
                                style={{ background: seriesVar(String(it.dataKey)) }}
                              />
                              {String(it.dataKey)}
                            </td>
                            <td className="pr-2 font-mono text-ink">{format(Number(it.value))}</td>
                            {p && p.ci_lo !== null && p.ci_hi !== null && lv > 0 && (
                              <td className="font-mono text-faint">
                                [{format(p.ci_lo)}, {format(p.ci_hi)}]
                              </td>
                            )}
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )
            }}
          />
          {ids.map((id) => (
            <Line
              key={id}
              dataKey={id}
              hide={hidden.has(id)}
              stroke={token(seriesVar(id))}
              strokeWidth={2}
              strokeDasharray={DASH[id]}
              dot={{ r: 3.5, strokeWidth: 0, fill: token(seriesVar(id)) }}
              activeDot={{ r: 5, stroke: token("--color-paper"), strokeWidth: 2 }}
              isAnimationActive={false}
              connectNulls
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )

  const table = (
    <table className="w-full min-w-[32rem] border-collapse text-sm">
      <caption className="sr-only">{title}: mean values with 95% bootstrap intervals</caption>
      <thead>
        <tr className="border-b border-rule-2 text-left">
          <th scope="col" className="py-2 pr-4 font-medium text-ink">
            Configuration
          </th>
          {levels.map((lv) => (
            <th key={lv} scope="col" className="py-2 pr-4 text-right font-medium text-ink">
              {lv}%
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {series.map((s) => (
          <tr key={s.id} className="border-b border-rule">
            <th scope="row" className="py-2 pr-4 text-left font-normal text-ink-2">
              {s.id}
            </th>
            {levels.map((lv) => {
              const p = s.points.find((q) => q.level === lv)
              return (
                <td key={lv} className="py-2 pr-4 text-right font-mono text-ink">
                  {p?.mean == null ? "–" : format(p.mean)}
                </td>
              )
            })}
          </tr>
        ))}
      </tbody>
    </table>
  )

  return (
    <ChartFrame
      title={title}
      summary={summary}
      howToRead={howToRead}
      chart={chart}
      table={table}
      height={height}
      legend={<SeriesLegend ids={ids} hidden={hidden} onToggle={toggle} />}
    />
  )
}
