/**
 * Accuracy check (master prompt §7): what the UI shows for the benchmark study must equal
 * study/results/summary.json, read here straight from the engine's output — not the app's copy.
 */
import { readFileSync } from "node:fs"
import { join } from "node:path"

import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import OverviewPage from "@/app/page"
import { findings, fmt, summary } from "@/lib/study"

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}))

const engine = (p: string): unknown => JSON.parse(readFileSync(join(__dirname, "..", "..", "..", "study", "results", p), "utf8"))

describe("benchmark study data", () => {
  it("the app's study data is the engine's output, unchanged", () => {
    const s = engine("summary.json") as typeof summary
    const f = engine("ui/findings.json") as typeof findings
    expect(summary.rq3.median_loss_ratio).toBe(s.rq3.median_loss_ratio)
    expect(summary.hypotheses.map((h) => [h.id, h.verdict])).toEqual(s.hypotheses.map((h) => [h.id, h.verdict]))
    expect(s.rq2.ranking).toMatchObject(summary.rq2.ranking) // every value the app keeps equals the engine's
    expect(s.rq2.friedman_stability).toMatchObject(summary.rq2.friedman_stability!)
    expect(findings.stability_curves).toEqual(f.stability_curves)
    expect(findings.heatmap).toEqual(f.heatmap)
  })

  it("the Overview shows the engine's numbers and verdicts", () => {
    const s = engine("summary.json") as typeof summary
    render(<OverviewPage />)
    expect(screen.getByText(fmt.ratio(s.rq3.median_loss_ratio))).toBeInTheDocument()
    expect(screen.getByText(fmt.pct(s.rq1.max_mean_f1_drop_pct))).toBeInTheDocument()
    expect(screen.getByText(`${s.rq3.n_faster} of ${s.rq3.n_configs}`)).toBeInTheDocument()
    const top = s.rq2.ranking[0]
    expect(screen.getByText(`${top.cfg} ${fmt.rho(top.spearman)}`)).toBeInTheDocument()
    for (const h of s.hypotheses) {
      const label = h.verdict.charAt(0).toUpperCase() + h.verdict.slice(1)
      expect(screen.getAllByText(label).length).toBeGreaterThan(0)
    }
    expect(screen.getByText(String(s.meta.n_jobs))).toBeInTheDocument()
  })
})
