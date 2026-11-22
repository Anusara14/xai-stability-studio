import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { StudioSteps } from "@/components/studio/steps"

import { DegradationLab } from "./degradation-lab"

export const metadata: Metadata = {
  title: "Degradation lab",
  description: "Add missing values and noise to the training data and preview exactly which cells change.",
}

export default function LabPage() {
  return (
    <>
      <PageHeader
        title="Degradation lab"
        lede="Damage a copy of the training data and see exactly which cells changed. The test set is never touched."
      />
      <StudioSteps current="/lab" />
      <DegradationLab />
    </>
  )
}
