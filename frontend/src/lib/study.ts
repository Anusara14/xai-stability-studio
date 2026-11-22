/**
 * The benchmark study, as produced by the engine (study/results → src/data/study by scripts/sync-study.mjs).
 * Validated once at import so a malformed file fails the build instead of rendering wrong numbers.
 */
import { z } from "zod"

// No eval-compiled parsers: zod probes `new Function`, which the CSP (rightly) blocks.
z.config({ jitless: true })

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
const Pair = z.object({
  A: z.string(),
  B: z.string(),
  n: z.number(),
  W: z.number(),
  p: z.number(),
  r_rb: z.number(),
  mean_a: z.number(),
  mean_b: z.number(),
  p_holm: z.number(),
  significant: z.boolean(),
})
const Row = z.record(z.string(), z.union([z.number(), z.string(), z.boolean(), z.null()]))

export const SummarySchema = z.object({
  meta: z.object({
    n_jobs: z.number(),
    datasets: z.record(z.string(), z.number()),
    repeats: z.number(),
    scenarios: z.array(z.string()),
    configs: z.array(z.string()),
    n_local: z.number(),
  }),
  rq1: Answer.extend({
    max_mean_f1_drop_pct: z.number(),
    worst: z.array(z.string()),
    friedman_f1: Friedman.nullable(),
    per_model: z.record(z.string(), z.object({ f1_baseline: z.number(), max_mean_f1_drop_pct: z.number(), worst_scenario: z.string() })),
  }),
  rq2: Answer.extend({
    friedman_stability: Friedman.nullable(),
    ranking: z.array(z.object({ cfg: z.string(), family: z.string(), spearman: z.number() })),
    family_means: z.record(z.string(), z.number()),
    planned_pairs: z.array(Pair),
  }),
  rq3: Answer.extend({ n_faster: z.number(), n_configs: z.number(), median_loss_ratio: z.number() }),
  rq4: Answer.extend({
    rule: z.string(),
    best_per_scenario: z.array(z.object({ scenario: z.string(), cfg: z.string(), f1: z.number(), spearman: z.number() })),
    pareto: z.record(z.string(), z.array(z.string())),
    stability_order_flips: z.array(z.array(z.string())),
  }),
  floors: z.array(Row),
  audc: z.array(Row),
  hypotheses: z.array(Hypothesis),
})

export const FindingsSchema = z.object({
  configs: z.array(z.object({ id: z.string(), family: z.string(), model: z.string() })),
  stability_curves: z.record(z.string(), z.array(Series)),
  performance_curves: z.record(z.string(), z.array(Series)),
  heatmap: z.object({ rows: z.array(z.string()), cols: z.array(z.string()), values: z.array(z.array(num)) }),
  frontier: z.array(z.object({ scenario: z.string(), cfg: z.string(), f1: z.number(), spearman: z.number(), pareto: z.boolean() })),
  decoupling: z.array(z.object({ cfg: z.string(), decoupling: z.number(), decoupling_any: z.number(), decoupling_top1: z.number() })),
  overall: z.array(
    z.object({
      cfg: z.string(),
      family: z.string(),
      spearman: z.number(),
      spearman_ci_lo: num,
      spearman_ci_hi: num,
      jaccard5: z.number(),
      cosine: z.number(),
    }),
  ),
  kendall_w: z.array(Row),
})

export type Summary = z.infer<typeof SummarySchema>
export type Findings = z.infer<typeof FindingsSchema>
export type Verdict = z.infer<typeof Hypothesis>["verdict"]
export type CurveSeries = z.infer<typeof Series>
export type PlannedPair = z.infer<typeof Pair>

/** Human label for a scenario id ("S3_miss20" → "20% missing"). */
export function scenarioName(id: string): string {
  const m: Record<string, string> = {
    S0_baseline: "Clean baseline",
    S1_miss05: "5% missing",
    S2_miss10: "10% missing",
    S3_miss20: "20% missing",
    S4_miss30: "30% missing",
    S5_noise05: "5% noise",
    S6_noise10: "10% noise",
    S7_noise20: "20% noise",
    S8_comb10: "10% + 10%",
    S9_comb20: "20% + 20%",
    S10_MAR20: "20% MAR",
    S11_miss20_KNN: "20% KNN",
  }
  if (m[id]) return m[id]
  // custom runs: C1_miss20_noise10_MAR → "20% missing + 10% noise (MAR)"
  const miss = id.match(/miss(\d+)/)?.[1]
  const noise = id.match(/noise(\d+)/)?.[1]
  const parts = [miss && `${Number(miss)}% missing`, noise && `${Number(noise)}% noise`].filter(Boolean)
  const tags = [id.includes("_MAR") && "MAR", id.includes("_KNN") && "KNN"].filter(Boolean)
  if (!parts.length) return id.replaceAll("_", " ")
  return `${parts.join(" + ")}${tags.length ? ` (${tags.join(", ")})` : ""}`
}

/** Hypothesis wording from the approved proposal (§7); verdicts come from summary.json. */
export const HYPOTHESIS_TEXT: Record<string, string> = {
  H1: "Built-in explanations of EBM and logistic regression are more stable than LIME at every level.",
  H2: "TreeSHAP is about as stable as EBM at low degradation and diverges at high degradation.",
  H3: "For every configuration, explanation stability falls faster than predictive performance.",
}

export const summary: Summary = SummarySchema.parse(summaryJson)
export const findings: Findings = FindingsSchema.parse(findingsJson)

/** Fixed categorical order — colour follows the configuration, never its rank. */
export const CONFIG_ORDER = ["LR-coef", "DT-imp", "EBM", "RF-SHAP", "XGB-SHAP", "RF-LIME", "XGB-LIME"] as const
/** Models share their configuration's colour (LR = LR-coef, RF = RF-SHAP, …). */
const MODEL_CFG: Record<string, string> = { LR: "LR-coef", DT: "DT-imp", EBM: "EBM", RF: "RF-SHAP", XGB: "XGB-SHAP" }
export function seriesVar(cfgOrModel: string): string {
  const cfg = MODEL_CFG[cfgOrModel] ?? cfgOrModel
  const i = CONFIG_ORDER.indexOf(cfg as (typeof CONFIG_ORDER)[number])
  return i >= 0 ? `var(--series-${i + 1})` : "var(--color-faint)"
}

export const fmt = {
  ratio: (x: number): string => `${x.toFixed(1)}×`,
  rho: (x: number): string => x.toFixed(3),
  pct: (x: number): string => `${x.toFixed(1)}%`,
  p: (x: number): string => (x < 0.001 ? "p < 0.001" : `p = ${x.toFixed(3)}`),
}
