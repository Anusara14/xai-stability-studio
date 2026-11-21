import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { Wire, WireNote } from "@/components/kit/wire"

export const metadata: Metadata = { title: "Stability dashboard" }

export default function RunsPage() {
  return (
    <>
      <PageHeader title="Stability dashboard" lede="Results of one custom run: how stable each explanation stayed, what it cost in accuracy, and where they disagree." />
      <WireNote />
      <div className="grid gap-8 lg:grid-cols-2">
        <Wire label="Stability curves" className="h-80" />
        <Wire label="Performance curves" className="h-80" />
        <Wire label="Accuracy–stability frontier" className="h-80" />
        <Wire label="Heatmap · Kendall's W · decoupling" className="h-80" />
      </div>
      <h2 className="mt-12 mb-4 text-[length:var(--text-md)] font-semibold">Explanation comparison</h2>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,16rem)_minmax(0,1fr)]">
        <Wire label="Instance picker" note="20 fixed test rows · label · feature values" className="h-80" />
        <Wire label="Baseline vs degraded importance bars" note="global or selected instance · side by side" className="h-80" />
      </div>
    </>
  )
}
