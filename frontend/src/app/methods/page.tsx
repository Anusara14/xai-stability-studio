import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { Wire, WireNote } from "@/components/kit/wire"

export const metadata: Metadata = { title: "Methods & glossary" }

export default function MethodsPage() {
  return (
    <>
      <PageHeader title="Methods & glossary" lede="What SHAP, LIME, EBM, Spearman ρ and the other terms mean, in plain English." />
      <WireNote />
      <div className="grid gap-8 lg:grid-cols-[minmax(0,14rem)_minmax(0,1fr)]">
        <Wire label="On this page (sticky)" className="h-72" />
        <div className="flex flex-col gap-4">
          <Wire label="How the study works" note="workflow diagram + 4 steps" className="h-56" />
          <Wire label="Glossary entries" note="term · one-line meaning · why it matters here" className="h-96" />
        </div>
      </div>
    </>
  )
}
