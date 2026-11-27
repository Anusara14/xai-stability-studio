"use client"

import { useMutation, useQuery } from "@tanstack/react-query"
import { Download, FileText } from "lucide-react"
import Link from "next/link"
import { useMemo, useState } from "react"
import { z } from "zod"

import { BarList } from "@/components/charts/bar-list"
import { ChartFrame } from "@/components/charts/chart-frame"
import { Frontier } from "@/components/charts/frontier"
import { Heatmap } from "@/components/charts/heatmap"
import { ImportanceCompare } from "@/components/charts/importance-compare"
import { StabilityCurves } from "@/components/charts/stability-curves"
import { EmptyState, ErrorState } from "@/components/kit/states"
import { JobStatusChip } from "@/components/studio/job-status"
import { Button, buttonVariants } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { api, ApiError, TERMINAL, type Progress as ProgressT } from "@/lib/api"
import { CONFIG_ORDER, FindingsSchema, fmt, scenarioName } from "@/lib/study"
import { useJobEvents } from "@/lib/use-job-events"

const RunSummary = z.object({
  meta: z.object({ repeats: z.number(), scenarios: z.array(z.string()), configs: z.array(z.string()), n_jobs: z.number() }),
  rq1: z.object({ answer: z.string() }),
  rq2: z.object({ answer: z.string() }),
  rq3: z.object({ answer: z.string() }).optional(),
  rq4: z.object({ answer: z.string() }),
})
const Explanations = z.record(
  z.string(),
  z.object({
    features: z.array(z.string()),
    global: z.record(z.string(), z.record(z.string(), z.array(z.number()))),
    local: z.object({
      instances: z.array(z.number()),
      pred: z.record(z.string(), z.record(z.string(), z.array(z.number()))),
      explanations: z.record(z.string(), z.record(z.string(), z.array(z.array(z.number())))),
    }),
  }),
)
const Instances = z.object({
  features: z.array(z.string()),
  rows: z.array(z.object({ index: z.number(), label: z.number(), values: z.array(z.union([z.number(), z.string(), z.null()])) })),
})

const MODEL_OF: Record<string, string> = {
  "LR-coef": "LR",
  "DT-imp": "DT",
  EBM: "EBM",
  "RF-SHAP": "RF",
  "XGB-SHAP": "XGB",
  "RF-LIME": "RF",
  "XGB-LIME": "XGB",
}

/** The more recent of the live-stream and polled states: a finished state wins, otherwise the one further along. */
export function newerProgress(live: ProgressT | null, polled: ProgressT): ProgressT {
  if (!live) return polled
  if (TERMINAL.includes(polled.status) && !TERMINAL.includes(live.status)) return polled
  return live.done >= polled.done ? live : polled
}

function Progress({ id }: { id: string }) {
  const status = useQuery({
    queryKey: ["status", id],
    queryFn: () => api.status(id),
    // Polling backs up the live stream: some proxies (a Cloudflare quick tunnel, for one) hold an SSE response until
    // it ends, so without this the page would sit at 0 until the run finished.
    refetchInterval: (q) => (q.state.data && TERMINAL.includes(q.state.data.status) ? false : 3000),
  })
  const live = useJobEvents(id, status.data ?? null)
  const cancel = useMutation({ mutationFn: () => api.cancel(id) })
  if (status.isPending) return <Skeleton className="h-32 w-full rounded-[var(--radius-panel)]" />
  if (status.isError)
    return (
      <ErrorState title="This run could not be found">
        {status.error instanceof ApiError ? status.error.message : "Check the link."}
      </ErrorState>
    )
  const p = newerProgress(live, status.data)
  if (p.status === "done") return <Dashboard id={id} />
  if (p.status === "failed")
    return (
      <ErrorState
        title="The run failed"
        action={
          <Link href="/run" className={buttonVariants({ variant: "outline" })}>
            Review the setup
          </Link>
        }
      >
        {p.error ?? "No reason was recorded."}
      </ErrorState>
    )
  if (p.status === "cancelled")
    return (
      <EmptyState
        title="This run was cancelled"
        action={
          <Link href="/run" className={buttonVariants({ variant: "outline" })}>
            Start another run
          </Link>
        }
      >
        It stopped after {p.done} of {p.total} training runs. Partial results are not kept.
      </EmptyState>
    )
  const pct = p.total ? Math.round((p.done / p.total) * 100) : 0
  return (
    <section aria-labelledby="prog-h" className="flex max-w-2xl flex-col gap-5 rounded-[var(--radius-panel)] border border-rule p-6">
      <div className="flex items-center justify-between gap-3">
        <h2 id="prog-h" className="text-[length:var(--text-md)] font-semibold">
          {p.status === "queued" ? "Waiting for a free worker" : "Training and explaining"}
        </h2>
        <JobStatusChip status={p.status} />
      </div>
      <div
        role="progressbar"
        aria-label="Run progress"
        aria-valuemin={0}
        aria-valuemax={p.total}
        aria-valuenow={p.done}
        aria-valuetext={`${p.done} of ${p.total} training runs`}
        className="h-2 overflow-hidden rounded-full bg-paper-3"
      >
        <div
          className="h-full origin-left bg-signal transition-transform duration-[var(--dur-long)] ease-[var(--ease-out)]"
          style={{ transform: `scaleX(${pct / 100})` }}
        />
      </div>
      <p className="text-sm text-ink-2" aria-live="polite">
        {p.done} of {p.total} training runs finished
        {p.estimate_s ? `; the estimate for the whole run was about ${Math.max(1, Math.round(p.estimate_s / 60))} min` : ""}. The analysis
        and figures follow the last run.
      </p>
      <Button
        variant="destructive"
        className="w-fit"
        onClick={() => cancel.mutate()}
        loading={cancel.isPending}
        disabled={p.status === "cancelling"}
      >
        {p.status === "cancelling" ? "Stopping after the current step" : "Cancel run"}
      </Button>
    </section>
  )
}

function Comparison({ ex, instances }: { ex: z.infer<typeof Explanations>[string]; instances: z.infer<typeof Instances> | null }) {
  const cfgs = CONFIG_ORDER.filter((c) => ex.global[c])
  const scen = Object.keys(ex.global[cfgs[0]] ?? {}).filter((s) => s !== "S0_baseline")
  const [cfg, setCfg] = useState<string>(cfgs[0])
  const [sc, setSc] = useState(scen[0])
  const [row, setRow] = useState<number | null>(null)
  const locals = ex.local.explanations
  const hasLocal = !!locals.S0_baseline?.[cfg]
  const pos = row == null ? -1 : ex.local.instances.indexOf(row)
  const baseline = pos >= 0 && hasLocal ? locals.S0_baseline[cfg][pos] : (ex.global[cfg]?.S0_baseline ?? [])
  const degraded = pos >= 0 && hasLocal ? (locals[sc]?.[cfg]?.[pos] ?? []) : (ex.global[cfg]?.[sc] ?? [])
  const m = MODEL_OF[cfg]
  const pred0 = pos >= 0 ? ex.local.pred.S0_baseline?.[m]?.[pos] : undefined
  const pred1 = pos >= 0 ? ex.local.pred[sc]?.[m]?.[pos] : undefined
  const sel = "h-10 rounded-[var(--radius-control)] border border-input bg-paper px-3 text-ink"
  return (
    <section aria-labelledby="cmp-h" className="flex flex-col gap-6">
      <h2 id="cmp-h" className="text-[length:var(--text-xl)] font-semibold">
        Explanation comparison
      </h2>
      <div className="flex flex-wrap gap-4">
        <label className="flex flex-col gap-2 text-sm text-ink">
          Configuration
          <select
            className={sel}
            value={cfg}
            onChange={(e) => {
              setCfg(e.target.value)
              if (!locals.S0_baseline?.[e.target.value]) setRow(null)
            }}
          >
            {cfgs.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-2 text-sm text-ink">
          Compare the clean baseline with
          <select className={sel} value={sc} onChange={(e) => setSc(e.target.value)}>
            {scen.map((s) => (
              <option key={s} value={s}>
                {scenarioName(s)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,16rem)_minmax(0,1fr)]">
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm text-ink">Explain</legend>
          <label className="flex items-center gap-2 text-sm text-ink">
            <input type="radio" name="row" checked={row == null} onChange={() => setRow(null)} className="accent-[var(--color-signal)]" />
            Whole model (global)
          </label>
          {hasLocal && instances && (
            <div className="max-h-72 overflow-y-auto rounded-[var(--radius-control)] border border-rule">
              {instances.rows.map((r) => (
                <label
                  key={r.index}
                  className="flex items-center gap-2 border-b border-rule px-3 py-2 text-sm text-ink-2 last:border-0 has-[:checked]:bg-signal-soft has-[:checked]:text-ink"
                >
                  <input
                    type="radio"
                    name="row"
                    checked={row === r.index}
                    onChange={() => setRow(r.index)}
                    className="accent-[var(--color-signal)]"
                  />
                  Test row {r.index}
                  <span className="ml-auto text-xs text-faint">label {r.label}</span>
                </label>
              ))}
            </div>
          )}
          {!hasLocal && <p className="text-xs text-faint">{cfg} has no local explanation.</p>}
        </fieldset>
        <div className="flex min-w-0 flex-col gap-4">
          {pos >= 0 && (
            <p className="text-sm text-ink-2">
              Prediction on the clean model: <span className="font-mono text-ink">{pred0}</span>; after damage:{" "}
              <span className="font-mono text-ink">{pred1}</span>.{" "}
              {pred0 === pred1 ? "The prediction held — compare whether the reasons did." : "The prediction itself changed."}
            </p>
          )}
          {pos >= 0 && instances && (
            <details className="text-sm text-ink-2">
              <summary className="w-fit cursor-pointer text-signal underline-offset-4 hover:underline">Feature values of this row</summary>
              <dl className="mt-2 grid grid-cols-2 gap-x-6 gap-y-1 sm:grid-cols-3">
                {instances.features.map((f, i) => (
                  <div key={f} className="flex justify-between gap-2 border-b border-rule py-1">
                    <dt className="truncate">{f}</dt>
                    <dd className="font-mono text-ink">{String(instances.rows.find((r) => r.index === row)?.values[i] ?? "–")}</dd>
                  </div>
                ))}
              </dl>
            </details>
          )}
          <ImportanceCompare features={ex.features} baseline={baseline} degraded={degraded} degradedLabel={scenarioName(sc)} />
        </div>
      </div>
    </section>
  )
}

function Dashboard({ id }: { id: string }) {
  const q = useQuery({ queryKey: ["results", id], queryFn: () => api.results(id), staleTime: Infinity })
  const parsed = useMemo(() => {
    if (!q.data) return null
    const f = FindingsSchema.safeParse(q.data.findings)
    const s = RunSummary.safeParse(q.data.summary)
    const e = Explanations.safeParse(q.data.explanations)
    const i = Instances.safeParse(q.data.instances)
    return f.success && s.success && e.success ? { f: f.data, s: s.data, e: e.data, i: i.success ? i.data : null } : null
  }, [q.data])
  if (q.isPending) return <Skeleton className="h-96 w-full rounded-[var(--radius-panel)]" />
  if (q.isError)
    return <ErrorState title="Results could not be loaded">{q.error instanceof ApiError ? q.error.message : "Try again."}</ErrorState>
  if (!parsed)
    return (
      <ErrorState title="These results are in an unexpected format">
        Re-run the experiment with the current version of the Studio.
      </ErrorState>
    )
  const { f, s, e, i } = parsed
  const ex = Object.values(e)[0]
  const families = Object.entries(f.stability_curves).filter(([, series]) => series.some((x) => x.points.length > 1))
  const perf = Object.entries(f.performance_curves).filter(([, series]) => series.some((x) => x.points.length > 1))
  const front = CONFIG_ORDER.filter((c) => f.frontier.some((p) => p.cfg === c)).map((cfg) => {
    const rows = f.frontier.filter((p) => p.cfg === cfg)
    return { cfg, f1: rows.reduce((a, r) => a + r.f1, 0) / rows.length, spearman: rows.reduce((a, r) => a + r.spearman, 0) / rows.length }
  })
  const hmRows = CONFIG_ORDER.filter((c) => f.heatmap.rows.includes(c))
  const kw = f.kendall_w.filter((r) => CONFIG_ORDER.includes(String(r.cfg) as (typeof CONFIG_ORDER)[number]))
  const kwCols = s.meta.scenarios
  const xLabel: Record<string, string> = { missing: "Missing cells (%)", noise: "Noise (% of SD)", combined: "Missing and noise, each (%)" }

  return (
    <div className="flex flex-col gap-14">
      <div className="flex flex-wrap gap-3">
        <a href={api.pdfUrl(id)} className={buttonVariants({ variant: "outline" })} download>
          <FileText aria-hidden /> Download PDF report
        </a>
        <a href={api.zipUrl(id)} className={buttonVariants({ variant: "outline" })} download>
          <Download aria-hidden /> Download tables and figures
        </a>
      </div>
      <dl className="grid gap-6 border-y border-rule py-6 md:grid-cols-2">
        {[
          ["Performance", s.rq1.answer],
          ["Stability", s.rq2.answer],
          ["Stability vs performance", s.rq3?.answer],
          ["Trade-off", s.rq4.answer],
        ].map(([k, v]) =>
          v ? (
            <div key={k} className="flex flex-col gap-1">
              <dt className="text-sm font-medium text-ink">{k}</dt>
              <dd className="text-sm text-ink-2">{v}</dd>
            </div>
          ) : null,
        )}
      </dl>
      {families.map(([fam, series]) => (
        <StabilityCurves
          key={fam}
          series={series}
          title={`Explanation stability: ${fam}`}
          summary="Rank agreement of each configuration's feature importance with its clean baseline (1 = unchanged)."
          xLabel={xLabel[fam] ?? "Degradation (%)"}
          howToRead={`Means over ${s.meta.repeats} repeat${s.meta.repeats === 1 ? "" : "s"}. Spearman ρ of 1.0 means features kept the same order of importance.`}
        />
      ))}
      {perf.map(([fam, series]) => (
        <StabilityCurves
          key={`p-${fam}`}
          series={series}
          title={`F1 as damage grows: ${fam}`}
          summary="F1 on the clean test set as a percentage of clean-data F1."
          xLabel={xLabel[fam] ?? "Degradation (%)"}
          yLabel="F1 as % of clean baseline"
          format={(v) => `${v.toFixed(1)}%`}
          domain={[80, 110]}
          howToRead="100 means no loss of accuracy. Each line is one model."
        />
      ))}
      <div className="grid gap-12 lg:grid-cols-2">
        <ChartFrame
          title="Accuracy–stability trade-off"
          summary="Mean over this run's degraded scenarios. Up and to the right is better."
          howToRead="Each point is one configuration: its mean F1 against its mean explanation stability."
          chart={<Frontier points={front} height={320} />}
          height={320}
          table={
            <table className="w-full text-sm">
              <tbody>
                {front.map((p) => (
                  <tr key={p.cfg} className="border-b border-rule">
                    <th scope="row" className="py-2 text-left font-normal text-ink-2">
                      {p.cfg}
                    </th>
                    <td className="text-right font-mono">{p.f1.toFixed(3)}</td>
                    <td className="text-right font-mono">{fmt.rho(p.spearman)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          }
        />
        <ChartFrame
          title="Same prediction, different explanation"
          summary="Share of fixed test rows whose prediction held while the explanation changed."
          howToRead="Top feature changed, or top-3 overlap below 0.5. Lower is better."
          height={240}
          chart={
            <BarList label="Decoupling" items={f.decoupling.map((d) => ({ id: d.cfg, value: d.decoupling }))} max={100} format={fmt.pct} />
          }
          table={
            <table className="w-full text-sm">
              <tbody>
                {f.decoupling.map((d) => (
                  <tr key={d.cfg} className="border-b border-rule">
                    <th scope="row" className="py-2 text-left font-normal text-ink-2">
                      {d.cfg}
                    </th>
                    <td className="text-right font-mono">{fmt.pct(d.decoupling)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          }
        />
      </div>
      <ChartFrame
        title="Stability by configuration and scenario"
        summary="Darker is more stable; every cell shows its value."
        howToRead="Read across a row to see where one explanation breaks."
        height={260}
        chart={
          <div className="overflow-x-auto">
            <Heatmap
              caption="Stability heatmap"
              rows={hmRows}
              cols={f.heatmap.cols}
              values={hmRows.map((r) => f.heatmap.values[f.heatmap.rows.indexOf(r)])}
              colLabel={scenarioName}
            />
          </div>
        }
        table={
          <div className="overflow-x-auto">
            <Heatmap
              caption="Stability values"
              rows={hmRows}
              cols={f.heatmap.cols}
              values={hmRows.map((r) => f.heatmap.values[f.heatmap.rows.indexOf(r)])}
              colLabel={scenarioName}
              format={(v) => v.toFixed(3)}
            />
          </div>
        }
      />
      {s.meta.repeats > 1 && kw.length > 0 && (
        <ChartFrame
          title="Agreement across repeats (Kendall's W)"
          summary="1 means every repeat ranked the features identically."
          howToRead="Kendall's W measures how consistently the repeats rank features within one scenario. Low values mean the explanation depends on which split you happened to draw."
          height={240}
          chart={
            <div className="overflow-x-auto">
              <Heatmap
                caption="Kendall's W"
                rows={kw.map((r) => String(r.cfg))}
                cols={kwCols}
                values={kw.map((r) => kwCols.map((c) => (typeof r[c] === "number" ? (r[c] as number) : null)))}
                colLabel={scenarioName}
              />
            </div>
          }
          table={
            <div className="overflow-x-auto">
              <Heatmap
                caption="Kendall's W values"
                rows={kw.map((r) => String(r.cfg))}
                cols={kwCols}
                values={kw.map((r) => kwCols.map((c) => (typeof r[c] === "number" ? (r[c] as number) : null)))}
                colLabel={scenarioName}
                format={(v) => v.toFixed(3)}
              />
            </div>
          }
        />
      )}
      {ex && <Comparison ex={ex} instances={i} />}
      <p className="max-w-[68ch] text-xs text-faint">
        Hypothesis verdicts are only reported for the benchmark study: their rules were written for its scenarios.
      </p>
    </div>
  )
}

export function RunView({ id }: { id: string }) {
  return <Progress id={id} />
}
