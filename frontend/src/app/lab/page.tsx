import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { Wire, WireNote } from "@/components/kit/wire"

export const metadata: Metadata = { title: "Degradation lab" }

export default function LabPage() {
  return (
    <>
      <PageHeader title="Degradation lab" lede="Damage a copy of the training data and see exactly which cells changed. The test set is never touched." />
      <WireNote />
      <div className="grid gap-8 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]">
        <div className="flex flex-col gap-4">
          <Wire label="Missing values slider" note="0–50%" className="h-24" />
          <Wire label="Noise slider" note="0–50% of each feature's SD" className="h-24" />
          <Wire label="Mechanism" note="MCAR / MAR toggle + which feature drives MAR" className="h-24" />
          <Wire label="Add as scenario" className="h-14" />
        </div>
        <Wire label="Before / after table" note="changed cells highlighted (outline + mark, not colour alone)" className="h-[28rem]" />
      </div>
    </>
  )
}
