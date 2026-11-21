import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { Wire, WireNote } from "@/components/kit/wire"

export const metadata: Metadata = { title: "Report export" }

export default function ExportPage() {
  return (
    <>
      <PageHeader title="Report export" lede="Download a finished run as a PDF summary, or as CSV tables, figures and JSON in one zip." />
      <WireNote />
      <div className="grid gap-6 md:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <Wire label="Choose a finished run" className="h-48" />
        <div className="flex flex-col gap-4">
          <Wire label="Download PDF report" className="h-20" />
          <Wire label="Download tables and figures (zip)" className="h-20" />
        </div>
      </div>
    </>
  )
}
