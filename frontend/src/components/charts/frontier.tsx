"use client"

import { CartesianGrid, LabelList, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts"

import { fmt, seriesVar } from "@/lib/study"
import { useTokens } from "@/lib/use-tokens"

export interface FrontierPoint {
  cfg: string
  f1: number
  spearman: number
  pareto?: boolean
}

interface FrontierProps {
  points: FrontierPoint[]
  height?: number
}

/** Accuracy (x) vs explanation stability (y): up and to the right is better on both. Every point is labelled. */
export function Frontier({ points, height = 360 }: FrontierProps) {
  const token = useTokens()
  const axis = { fontSize: 12, fill: token("--color-faint") }
  const xs = points.map((p) => p.f1)
  const ys = points.map((p) => p.spearman)
  const pad = (a: number[], f: number) => [Math.min(...a) - f, Math.max(...a) + f] as [number, number]
  return (
    <div style={{ height }} className="min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ top: 16, right: 96, bottom: 28, left: 8 }}>
          <CartesianGrid stroke={token("--color-rule")} />
          <XAxis
            type="number"
            dataKey="f1"
            domain={pad(xs, 0.01)}
            tick={axis}
            tickFormatter={(v: number) => v.toFixed(2)}
            label={{ value: "Mean F1 (higher is more accurate)", position: "insideBottom", offset: -18, ...axis }}
          />
          <YAxis
            type="number"
            dataKey="spearman"
            domain={pad(ys, 0.03)}
            tick={axis}
            width={52}
            tickFormatter={(v: number) => v.toFixed(2)}
            label={{ value: "Mean stability ρ", angle: -90, position: "insideLeft", style: { ...axis, textAnchor: "middle" } }}
          />
          <ZAxis range={[90, 90]} />
          <Tooltip
            cursor={false}
            content={({ active, payload }) => {
              const p = active && payload?.[0] ? (payload[0].payload as FrontierPoint) : null
              if (!p) return null
              return (
                <div className="rounded-[var(--radius-control)] border border-rule bg-paper px-3 py-2 text-xs shadow-[var(--shadow-pop)]">
                  <p className="font-medium text-ink">{p.cfg}</p>
                  <p className="font-mono text-ink-2">
                    F1 {p.f1.toFixed(3)}, ρ {fmt.rho(p.spearman)}
                  </p>
                  {p.pareto && <p className="text-good">On the trade-off frontier</p>}
                </div>
              )
            }}
          />
          {points.map((p) => (
            <Scatter key={p.cfg} data={[p]} fill={token(seriesVar(p.cfg))} stroke={token("--color-ink")} strokeWidth={p.pareto ? 1.5 : 0}>
              <LabelList dataKey="cfg" position="right" offset={10} style={{ fontSize: 12, fill: token("--color-ink") }} />
            </Scatter>
          ))}
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  )
}
