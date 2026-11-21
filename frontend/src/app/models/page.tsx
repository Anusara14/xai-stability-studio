import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { Wire, WireNote } from "@/components/kit/wire"

export const metadata: Metadata = { title: "Models & explainers" }

export default function ModelsPage() {
  return (
    <>
      <PageHeader title="Models & explainers" lede="Choose glass-box models that explain themselves, black boxes explained after the fact, or both." />
      <WireNote />
      <h2 className="mb-4 text-[length:var(--text-md)] font-semibold">Built-in explanations</h2>
      <div className="mb-10 grid gap-4 md:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1fr)]">
        <Wire label="EBM · term importance" note="selectable card: what it is, what explanation it gives, cost" className="h-36" />
        <Wire label="Logistic regression · |coefficient|" className="h-36" />
        <Wire label="Decision tree · impurity" className="h-36" />
      </div>
      <h2 className="mb-4 text-[length:var(--text-md)] font-semibold">Post-hoc explanations</h2>
      <div className="grid gap-4 md:grid-cols-2">
        <Wire label="Random forest → TreeSHAP · LIME" className="h-36" />
        <Wire label="XGBoost → TreeSHAP · LIME" className="h-36" />
      </div>
    </>
  )
}
