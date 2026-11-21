import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { Wire, WireNote } from "@/components/kit/wire"

export const metadata: Metadata = { title: "Research findings" }

export default function FindingsPage() {
  return (
    <>
      <PageHeader title="Research findings" lede="One tab per research question: the chart, the plain-language answer, and the statistical test behind it." />
      <WireNote />
      <div className="mb-6 flex flex-wrap gap-2">
        {["RQ1 Performance", "RQ2 Stability", "RQ3 Decoupling", "RQ4 Trade-off", "Hypotheses"].map((t, i) => (
          <span key={t} className={`rounded-[var(--radius-control)] border px-3 py-2 text-sm ${i === 1 ? "border-signal text-signal" : "border-rule text-ink-2"}`}>{t}</span>
        ))}
      </div>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Wire label="Interactive chart" note="Stability curves · missingness / noise switch · legend toggles · Chart/Table" className="h-96" />
        <div className="flex flex-col gap-4">
          <Wire label="Plain-language answer" note="from summary.json rq2.answer" className="h-32" />
          <Wire label="Statistic readouts" note="Friedman χ², p, blocks, Nemenyi CD; planned Wilcoxon pairs with Holm p and r" className="h-44" />
          <Wire label="Methods drawer" note="design, metrics, blocks, corrections" className="h-16" />
        </div>
      </div>
      <div className="mt-10 grid gap-8 md:grid-cols-2">
        <Wire label="Heatmap · configuration × scenario" className="h-64" />
        <Wire label="Mean ranks with critical difference" className="h-64" />
      </div>
    </>
  )
}
