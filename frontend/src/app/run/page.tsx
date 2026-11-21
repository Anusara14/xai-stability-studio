import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { Wire, WireNote } from "@/components/kit/wire"

export const metadata: Metadata = { title: "Run experiment" }

export default function RunPage() {
  return (
    <>
      <PageHeader title="Run experiment" lede="Check the setup and the time estimate, then start. You can leave this page; the run continues." />
      <WireNote />
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
        <div className="flex flex-col gap-4">
          <Wire label="Setup summary" note="dataset · target · models · scenarios · repeats" className="h-40" />
          <Wire label="Live progress (SSE)" note="jobs done / total · elapsed vs estimate · Cancel" className="h-40" />
        </div>
        <div className="flex flex-col gap-4">
          <Wire label="Time estimate + warnings" className="h-32" />
          <Wire label="Start run" className="h-14" />
        </div>
      </div>
      <h2 className="mt-12 mb-4 text-[length:var(--text-md)] font-semibold">Job history</h2>
      <Wire label="History table" note="status chip (icon + label) · dataset · created · open dashboard" className="h-48" />
    </>
  )
}
