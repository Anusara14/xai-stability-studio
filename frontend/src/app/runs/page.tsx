import type { Metadata } from "next"
import Link from "next/link"

import { PageHeader } from "@/components/kit/page-header"
import { HistoryTable } from "@/components/studio/history-table"
import { buttonVariants } from "@/components/ui/button"

export const metadata: Metadata = { title: "Stability dashboard", description: "Open the results of a custom stability run." }

export default function RunsPage() {
  return (
    <>
      <PageHeader
        title="Stability dashboard"
        lede="Open a run to see how stable each explanation stayed, what it cost in accuracy, and where explanations disagree."
        actions={
          <Link href="/findings" className={buttonVariants({ variant: "outline" })}>
            See the benchmark study instead
          </Link>
        }
      />
      <HistoryTable />
    </>
  )
}
