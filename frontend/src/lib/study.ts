/**
 * The benchmark study, as produced by the engine (study/results → src/data/study by scripts/sync-study.mjs).
 * Validated once at import so a malformed file fails the build instead of rendering wrong numbers.
 */
import { z } from "zod"

import findingsJson from "@/data/study/findings.json"
import summaryJson from "@/data/study/summary.json"

const num = z.number().nullable()

const Point = z.object({ level: z.number(), scenario: z.string(), mean: num, ci_lo: num, ci_hi: num })
const Series = z.object({ id: z.string(), points: z.array(Point) })
const Friedman = z.object({
  chi2: z.number(),
  p: z.number(),
  n_blocks: z.number(),
  k: z.number(),
  mean_ranks: z.record(z.string(), z.number()),
  critical_difference: z.number(),
})
const Hypothesis = z.object({
  id: z.enum(["H1", "H2", "H3"]),
  verdict: z.enum(["supported", "partly supported", "not supported", "not evaluable"]),
  rule: z.string(),
  tests: z.array(z.record(z.string(), z.unknown())),
})
const Answer = z.object({ answer: z.string() })

export const SummarySchema = z.object({
  meta: z.object({
    n_jobs: z.number(),
    datasets: z.record(z.string(), z.number()),
    repeats: z.number(),
    scenarios: z.array(z.string()),
    configs: z.array(z.string()),
    n_local: z.number(),
  }),
  rq1: Answer.extend({ max_mean_f1_drop_pct: z.number(), friedman_f1: Friedman.nullable() }),
  rq2: Answer.extend({
    friedman_stability: Friedman.nullable(),
    ranking: z.array(z.object({ cfg: z.string(), family: z.string(), spearman: z.number() })),
  }),
  rq3: Answer.extend({ n_faster: z.number(), n_configs: z.number(), median_loss_ratio: z.number() }),
  rq4: Answer.extend({ best_per_scenario: z.array(z.object({ scenario: z.string(), cfg: z.string() })) }),
  hypotheses: z.array(Hypothesis),
})

export const FindingsSchema = z.object({
  configs: z.array(z.object({ id: z.string(), family: z.string(), model: z.string() })),
  stability_curves: z.record(z.string(), z.array(Series)),
  performance_curves: z.record(z.string(), z.array(Series)),
  heatmap: z.object({ rows: z.array(z.string()), cols: z.array(z.string()), values: z.array(z.array(num)) }),
})

export type Summary = z.infer<typeof SummarySchema>
export type Findings = z.infer<typeof FindingsSchema>
export type Verdict = z.infer<typeof Hypothesis>["verdict"]
export type CurveSeries = z.infer<typeof Series>

export const summary: Summary = SummarySchema.parse(summaryJson)
export const findings: Findings = FindingsSchema.parse(findingsJson)

/** Fixed categorical order — colour follows the configuration, never its rank. */
export const CONFIG_ORDER = ["LR-coef", "DT-imp", "EBM", "RF-SHAP", "XGB-SHAP", "RF-LIME", "XGB-LIME"] as const
export function seriesVar(cfg: string): string {
  const i = CONFIG_ORDER.indexOf(cfg as (typeof CONFIG_ORDER)[number])
  return i >= 0 ? `var(--series-${i + 1})` : "var(--color-faint)"
}

export const fmt = {
  ratio: (x: number): string => `${x.toFixed(1)}×`,
  rho: (x: number): string => x.toFixed(3),
  pct: (x: number): string => `${x.toFixed(1)}%`,
  p: (x: number): string => (x < 0.001 ? "p < 0.001" : `p = ${x.toFixed(3)}`),
}
