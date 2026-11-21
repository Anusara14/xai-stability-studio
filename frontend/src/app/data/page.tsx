import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { Wire, WireNote } from "@/components/kit/wire"

export const metadata: Metadata = { title: "Datasets" }

export default function DataPage() {
  return (
    <>
      <PageHeader title="Datasets" lede="Start from one of the three benchmarks, or upload a CSV of your own (up to 5 MB, 50,000 rows and 100 features)." />
      <WireNote />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_minmax(0,1fr)]">
        <Wire label="Breast Cancer (selected)" note="rows · features · class balance · licence" className="h-44" />
        <Wire label="Heart Disease" className="h-44" />
        <Wire label="Wine Quality (red)" className="h-44" />
      </div>
      <div className="mt-10 grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
        <Wire label="Drop a CSV here, or choose a file" note="validation errors appear inline, in plain words" className="h-56" />
        <div className="flex flex-col gap-4">
          <Wire label="Target picker" note="column · positive class or threshold" className="h-28" />
          <Wire label="Profile" note="rows, features, missing %, class-balance bar, column table" className="h-64" />
        </div>
      </div>
    </>
  )
}
