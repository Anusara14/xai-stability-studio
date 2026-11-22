import type { Metadata } from "next"
import { Suspense } from "react"

import { PageHeader } from "@/components/kit/page-header"
import { ChartSkeleton } from "@/components/kit/states"
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { buttonVariants } from "@/components/ui/button"
import { summary } from "@/lib/study"

import { FindingsTabs } from "./findings-tabs"

export const metadata: Metadata = {
  title: "Research findings",
  description: "Answers to RQ1–RQ4 with the charts, statistical tests and hypothesis verdicts from the full study.",
}

function Methods() {
  const m = summary.meta
  return (
    <Sheet>
      <SheetTrigger className={buttonVariants({ variant: "outline" })}>How the study was run</SheetTrigger>
      <SheetContent side="right" className="w-[min(32rem,92vw)] gap-5 overflow-y-auto bg-paper p-6 sm:max-w-none">
        <SheetTitle className="font-display text-lg text-ink">How the study was run</SheetTitle>
        <SheetDescription className="text-sm text-ink-2">The design behind every number on this page.</SheetDescription>
        <div className="flex flex-col gap-4 text-sm leading-relaxed text-ink-2">
          <p>
            {Object.keys(m.datasets).length} UCI datasets, {m.scenarios.length} scenarios (one clean baseline and {m.scenarios.length - 1}{" "}
            kinds of damage), {m.repeats} repeats each: {m.n_jobs} training runs.
          </p>
          <p>
            Each repeat uses a stratified 70/30 split. Only the training split is damaged; the test set stays clean. Models were tuned once
            on clean data with 5-fold cross-validation and then frozen.
          </p>
          <p>
            Explanations are turned into feature-importance shares that add up to 1, so built-in, SHAP and LIME explanations can be compared
            on one scale. Stability compares each damaged run with its own clean baseline.
          </p>
          <p>
            Configurations are compared with the Friedman test over dataset × scenario blocks, then Nemenyi. Planned pairs use the Wilcoxon
            signed-rank test with Holm correction; effect sizes are matched-pairs rank-biserial r.
          </p>
          <p>Local stability and decoupling use {m.n_local} fixed test instances per repeat.</p>
        </div>
      </SheetContent>
    </Sheet>
  )
}

async function Tabs({ searchParams }: { searchParams: Promise<{ tab?: string | string[] }> }) {
  const { tab } = await searchParams
  return <FindingsTabs initial={typeof tab === "string" ? tab : undefined} />
}

export default function FindingsPage({ searchParams }: PageProps<"/findings">) {
  return (
    <>
      <PageHeader
        title="Research findings"
        lede="One tab per research question: the chart, the plain-language answer, and the statistical test behind it."
        actions={<Methods />}
      />
      <Suspense fallback={<ChartSkeleton height={480} label="Loading findings" />}>
        <Tabs searchParams={searchParams} />
      </Suspense>
    </>
  )
}
