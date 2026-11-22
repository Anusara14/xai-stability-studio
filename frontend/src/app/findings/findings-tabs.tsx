"use client"

import { useMemo, useState } from "react"

import { BarList } from "@/components/charts/bar-list"
import { ChartFrame } from "@/components/charts/chart-frame"
import { Frontier } from "@/components/charts/frontier"
import { Heatmap } from "@/components/charts/heatmap"
import { StabilityCurves } from "@/components/charts/stability-curves"
import { Readout } from "@/components/kit/readout"
import { Verdict } from "@/components/kit/verdict"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { CONFIG_ORDER, findings, fmt, HYPOTHESIS_TEXT, scenarioName, summary } from "@/lib/study"

const TABS = [
  { id: "performance", label: "RQ1 Performance" },
  { id: "stability", label: "RQ2 Stability" },
  { id: "decoupling", label: "RQ3 Decoupling" },
  { id: "trade-off", label: "RQ4 Trade-off" },
  { id: "hypotheses", label: "Hypotheses" },
] as const
type TabId = (typeof TABS)[number]["id"]

const FAMILY_LABEL: Record<string, { x: string; name: string }> = {
  missing: { x: "Missing cells in training data (%)", name: "Missing values" },
  noise: { x: "Gaussian noise (% of each feature's SD)", name: "Noise" },
  combined: { x: "Missing values and noise, each (%)", name: "Both" },
}

function Answer({ text }: { text: string }) {
  return <p className="max-w-[68ch] border-l-2 border-signal pl-4 text-ink">{text}</p>
}

function FamilySwitch({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <ToggleGroup
      value={[value]}
      onValueChange={(v: string[]) => v.length && onChange(v[0])}
      aria-label="Type of damage"
      className="w-fit rounded-[var(--radius-control)] border border-rule p-0.5"
    >
      {Object.entries(FAMILY_LABEL).map(([k, v]) => (
        <ToggleGroupItem key={k} value={k} className="h-8 px-3 text-sm">
          {v.name}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}

function Table({ head, rows, caption }: { head: string[]; rows: (string | number)[][]; caption: string }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[30rem] text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-rule-2 text-left">
            {head.map((h, i) => (
              <th key={h} scope="col" className={`py-2 pr-4 font-medium text-ink ${i ? "text-right" : ""}`}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={String(r[0]) + String(r[1])} className="border-b border-rule">
              {r.map((c, i) =>
                i === 0 ? (
                  <th key={i} scope="row" className="py-2 pr-4 text-left font-normal text-ink-2">
                    {c}
                  </th>
                ) : (
                  <td key={i} className="py-2 pr-4 text-right font-mono text-ink">
                    {c}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Performance() {
  const [fam, setFam] = useState("missing")
  const { rq1 } = summary
  const fr = rq1.friedman_f1
  return (
    <div className="flex flex-col gap-10">
      <Answer text={rq1.answer} />
      {fr && (
        <dl className="flex flex-wrap gap-10">
          <Readout label="Friedman χ² (F1 across models)" value={fr.chi2.toFixed(1)} />
          <Readout label="p" value={fmt.p(fr.p).replace("p ", "")} />
          <Readout label="Blocks (dataset × scenario)" value={String(fr.n_blocks)} />
          <Readout label="Largest mean F1 drop" value={fmt.pct(rq1.max_mean_f1_drop_pct)} />
        </dl>
      )}
      <FamilySwitch value={fam} onChange={setFam} />
      <StabilityCurves
        key={fam}
        series={findings.performance_curves[fam]}
        title={`F1 as damage grows: ${FAMILY_LABEL[fam].name.toLowerCase()}`}
        summary="F1 on the clean test set, as a percentage of the same split's clean-data F1. 100 means no loss."
        xLabel={FAMILY_LABEL[fam].x}
        yLabel="F1 as % of clean baseline"
        format={(v) => `${v.toFixed(1)}%`}
        domain={[90, 104]}
        howToRead="Each line is one model. A value of 98 means the model kept 98% of the F1 it reached on clean training data. Lines close to 100 mean the damage barely hurt predictions."
      />
      <Table
        caption="F1 per model"
        head={["Model", "Clean-data F1", "Largest mean drop", "Where"]}
        rows={Object.entries(rq1.per_model).map(([m, v]) => [
          m,
          v.f1_baseline.toFixed(3),
          fmt.pct(v.max_mean_f1_drop_pct),
          scenarioName(v.worst_scenario),
        ])}
      />
    </div>
  )
}

function Stability() {
  const [fam, setFam] = useState("missing")
  const { rq2 } = summary
  const fr = rq2.friedman_stability
  const ranking = findings.overall
    .slice()
    .sort((a, b) => b.spearman - a.spearman)
    .map((o) => ({ id: o.cfg, value: o.spearman, lo: o.spearman_ci_lo, hi: o.spearman_ci_hi }))
  const ranks = fr ? Object.entries(fr.mean_ranks).sort((a, b) => a[1] - b[1]) : []
  const hm = findings.heatmap
  const hmRows = CONFIG_ORDER.filter((c) => hm.rows.includes(c))
  return (
    <div className="flex flex-col gap-12">
      <Answer text={rq2.answer} />
      {fr && (
        <dl className="flex flex-wrap gap-10">
          <Readout label="Friedman χ² (stability)" value={fr.chi2.toFixed(1)} />
          <Readout label="p" value={fmt.p(fr.p).replace("p ", "")} />
          <Readout label="Blocks" value={String(fr.n_blocks)} />
          <Readout label="Nemenyi critical difference" value={fr.critical_difference.toFixed(2)} />
        </dl>
      )}
      <FamilySwitch value={fam} onChange={setFam} />
      <StabilityCurves
        key={fam}
        series={findings.stability_curves[fam]}
        title={`Explanation stability: ${FAMILY_LABEL[fam].name.toLowerCase()}`}
        summary="Rank agreement between each degraded run's feature importance and its clean baseline (1 = unchanged)."
        xLabel={FAMILY_LABEL[fam].x}
        howToRead="Spearman ρ compares the order of features by importance before and after the damage. 1.0 is the same order; 0.8 means several features swapped places. Means over 3 datasets × 10 repeats."
      />
      <div className="grid gap-12 lg:grid-cols-2">
        <ChartFrame
          title="Overall stability with 95% intervals"
          summary={`${ranking[0].id} kept its explanations most stable; ${ranking[ranking.length - 1].id} least.`}
          howToRead="Mean Spearman ρ over every degraded scenario. The thin black line is the 95% bootstrap interval of the mean over dataset × scenario blocks."
          height={260}
          chart={<BarList label="Mean stability by configuration" items={ranking} min={0.5} max={1} format={fmt.rho} />}
          table={
            <Table
              caption="Mean stability"
              head={["Configuration", "Mean ρ", "95% CI"]}
              rows={ranking.map((r) => [r.id, fmt.rho(r.value), `${fmt.rho(r.lo ?? 0)} – ${fmt.rho(r.hi ?? 0)}`])}
            />
          }
        />
        {fr && (
          <ChartFrame
            title="Mean rank (1 = most stable)"
            summary={`Configurations whose mean ranks differ by more than ${fr.critical_difference.toFixed(2)} differ significantly (Nemenyi, α = 0.05).`}
            howToRead="In each of the 33 dataset × scenario blocks the configurations are ranked by stability; this is the average rank. Shorter bars are better."
            height={260}
            chart={
              <BarList
                label="Mean rank"
                items={ranks.map(([id, v]) => ({ id, value: v }))}
                min={0}
                max={CONFIG_ORDER.length}
                format={(v) => v.toFixed(2)}
              />
            }
            table={<Table caption="Mean ranks" head={["Configuration", "Mean rank"]} rows={ranks.map(([id, v]) => [id, v.toFixed(2)])} />}
          />
        )}
      </div>
      <ChartFrame
        title="Stability by configuration and scenario"
        summary="Darker cells are more stable. Every cell shows its value."
        howToRead="Rows are configurations, columns are damage scenarios. Read across a row to see where one explanation breaks; read down a column to compare explanations under the same damage."
        height={300}
        chart={
          <div className="overflow-x-auto">
            <Heatmap
              caption="Mean Spearman ρ by configuration and scenario"
              rows={hmRows}
              cols={hm.cols}
              values={hmRows.map((r) => hm.values[hm.rows.indexOf(r)])}
              colLabel={scenarioName}
            />
          </div>
        }
        table={
          <Table
            caption="Mean Spearman ρ"
            head={["Configuration", ...hm.cols.map(scenarioName)]}
            rows={hmRows.map((r) => [r, ...hm.values[hm.rows.indexOf(r)].map((v) => (v == null ? "–" : v.toFixed(3)))])}
          />
        }
      />
      <section className="flex flex-col gap-4">
        <h3 className="text-[length:var(--text-md)] font-semibold">Planned comparisons</h3>
        <p className="max-w-[68ch] text-sm text-ink-2">
          Wilcoxon signed-rank tests over the 33 blocks, Holm-corrected. r is the matched-pairs rank-biserial effect size (positive when the
          first configuration is more stable).
        </p>
        <Table
          caption="Planned Wilcoxon comparisons"
          head={["Comparison", "Mean ρ (first)", "Mean ρ (second)", "W", "Holm p", "r", "Significant"]}
          rows={rq2.planned_pairs.map((p) => [
            `${p.A} vs ${p.B}`,
            fmt.rho(p.mean_a),
            fmt.rho(p.mean_b),
            p.W.toFixed(1),
            p.p_holm < 0.001 ? "< 0.001" : p.p_holm.toFixed(3),
            p.r_rb.toFixed(2),
            p.significant ? "yes" : "no",
          ])}
        />
      </section>
    </div>
  )
}

function Decoupling() {
  const { rq3, floors } = summary
  const dec = findings.decoupling
  const lime = floors.filter((f) => f.kind === "lime_seed")
  const overall = new Map(findings.overall.map((o) => [o.cfg, o.spearman]))
  const h3 = summary.hypotheses.find((h) => h.id === "H3")
  return (
    <div className="flex flex-col gap-12">
      <Answer text={rq3.answer} />
      <ChartFrame
        title="Same prediction, different explanation"
        summary="Share of fixed test instances whose prediction stayed the same while the local explanation changed (top feature changed, or top-3 overlap below 0.5)."
        howToRead="Lower is better. The decision tree is not shown because it has no local explanation. The table shows the same rate under a looser rule (any top-3 change) and a stricter one (top feature changed)."
        height={220}
        chart={<BarList label="Decoupling rate" items={dec.map((d) => ({ id: d.cfg, value: d.decoupling }))} max={100} format={fmt.pct} />}
        table={
          <Table
            caption="Decoupling under three rules"
            head={["Configuration", "Any top-3 change", "Primary rule", "Top-1 changed"]}
            rows={dec.map((d) => [d.cfg, fmt.pct(d.decoupling_any), fmt.pct(d.decoupling), fmt.pct(d.decoupling_top1)])}
          />
        }
      />
      {h3 && (
        <section className="flex flex-col gap-4">
          <h3 className="text-[length:var(--text-md)] font-semibold">Stability loss vs F1 loss (H3)</h3>
          <Table
            caption="Stability loss versus F1 loss"
            head={["Configuration", "Stability loss", "F1 loss", "Holm p", "Faster?"]}
            rows={h3.tests.map((t) => [
              String(t.cfg),
              fmt.pct(Number(t.mean_stability_loss)),
              fmt.pct(Number(t.mean_f1_loss)),
              Number(t.p_holm) < 0.001 ? "< 0.001" : Number(t.p_holm).toFixed(3),
              t.passes ? "yes" : "no",
            ])}
          />
        </section>
      )}
      <section className="flex flex-col gap-4">
        <h3 className="text-[length:var(--text-md)] font-semibold">Is LIME&apos;s change just its own randomness?</h3>
        <p className="max-w-[68ch] text-sm text-ink-2">
          LIME samples randomly, so it was re-run on the same clean model with new seeds. If the damaged-data change were only that
          randomness, the two numbers below would be close.
        </p>
        <Table
          caption="LIME noise floor"
          head={["Configuration", "Same model, new LIME seed", "Damaged training data"]}
          rows={lime.map((f) => [String(f.cfg), fmt.rho(Number(f.spearman)), fmt.rho(overall.get(String(f.cfg)) ?? 0)])}
        />
      </section>
    </div>
  )
}

function TradeOff() {
  const { rq4 } = summary
  const scenarios = [...new Set(findings.frontier.map((f) => f.scenario))]
  const [sc, setSc] = useState("all")
  const points = useMemo(() => {
    if (sc !== "all") return findings.frontier.filter((f) => f.scenario === sc)
    return CONFIG_ORDER.map((cfg) => {
      const rows = findings.frontier.filter((f) => f.cfg === cfg)
      return {
        cfg,
        f1: rows.reduce((a, r) => a + r.f1, 0) / rows.length,
        spearman: rows.reduce((a, r) => a + r.spearman, 0) / rows.length,
      }
    })
  }, [sc])
  return (
    <div className="flex flex-col gap-10">
      <Answer text={rq4.answer} />
      <label className="flex w-fit flex-col gap-2 text-sm text-ink">
        Scenario
        <select
          value={sc}
          onChange={(e) => setSc(e.target.value)}
          className="h-10 rounded-[var(--radius-control)] border border-input bg-paper px-3 text-ink"
        >
          <option value="all">All degraded scenarios (mean)</option>
          {scenarios.map((s) => (
            <option key={s} value={s}>
              {scenarioName(s)}
            </option>
          ))}
        </select>
      </label>
      <ChartFrame
        title="Accuracy–stability frontier"
        summary="Up and to the right is better on both. Outlined points are not beaten on both axes by any other configuration."
        howToRead={rq4.rule}
        chart={<Frontier points={points} />}
        table={
          <Table
            caption="Frontier points"
            head={["Configuration", "Mean F1", "Mean ρ"]}
            rows={points.map((p) => [p.cfg, p.f1.toFixed(3), fmt.rho(p.spearman)])}
          />
        }
      />
      <Table
        caption="Best trade-off per scenario"
        head={["Scenario", "Best configuration", "F1", "ρ"]}
        rows={rq4.best_per_scenario.map((b) => [scenarioName(b.scenario), b.cfg, b.f1.toFixed(3), fmt.rho(b.spearman)])}
      />
      {rq4.stability_order_flips.length > 0 && (
        <p className="max-w-[68ch] text-sm text-ink-2">
          Order swaps between low and high damage: {rq4.stability_order_flips.map((f) => f.join(" and ")).join("; ")}.
        </p>
      )}
    </div>
  )
}

function Hypotheses() {
  return (
    <ol className="flex flex-col divide-y divide-rule border-y border-rule">
      {summary.hypotheses.map((h) => (
        <li key={h.id} className="grid gap-4 py-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] lg:gap-12">
          <div className="flex flex-col gap-3">
            <div className="flex items-center gap-3">
              <h3 className="text-[length:var(--text-lg)] font-semibold">{h.id}</h3>
              <Verdict value={h.verdict} />
            </div>
            <p className="text-ink">{HYPOTHESIS_TEXT[h.id]}</p>
          </div>
          <div className="flex flex-col gap-2">
            <p className="text-sm font-medium text-ink">Rule fixed before the run</p>
            <p className="text-sm text-ink-2">{h.rule}</p>
          </div>
        </li>
      ))}
    </ol>
  )
}

const isTab = (v: unknown): v is TabId => TABS.some((t) => t.id === v)

/** The tab comes from the server (so the first paint already has content) and is then kept
 * client-side; the URL is updated without a navigation so tabs stay shareable. */
export function FindingsTabs({ initial }: { initial?: string }) {
  const [tab, setTab] = useState<TabId>(isTab(initial) ? initial : "stability")
  const select = (v: unknown) => {
    if (!isTab(v)) return
    setTab(v)
    window.history.replaceState(null, "", `/findings?tab=${v}`)
  }
  return (
    <Tabs value={tab} onValueChange={select} className="gap-10">
      <TabsList variant="line" className="h-auto w-full flex-wrap justify-start gap-x-1 border-b border-rule pb-0">
        {TABS.map((t) => (
          <TabsTrigger
            key={t.id}
            value={t.id}
            className="h-10 flex-none px-3 group-data-[variant=line]/tabs-list:after:bg-signal data-active:text-signal"
          >
            {t.label}
          </TabsTrigger>
        ))}
      </TabsList>
      <TabsContent value="performance">
        <h2 className="sr-only">{TABS.find((x) => x.id === "performance")!.label}</h2>
        <Performance />
      </TabsContent>
      <TabsContent value="stability">
        <h2 className="sr-only">{TABS.find((x) => x.id === "stability")!.label}</h2>
        <Stability />
      </TabsContent>
      <TabsContent value="decoupling">
        <h2 className="sr-only">{TABS.find((x) => x.id === "decoupling")!.label}</h2>
        <Decoupling />
      </TabsContent>
      <TabsContent value="trade-off">
        <h2 className="sr-only">{TABS.find((x) => x.id === "trade-off")!.label}</h2>
        <TradeOff />
      </TabsContent>
      <TabsContent value="hypotheses">
        <h2 className="sr-only">{TABS.find((x) => x.id === "hypotheses")!.label}</h2>
        <Hypotheses />
      </TabsContent>
    </Tabs>
  )
}
