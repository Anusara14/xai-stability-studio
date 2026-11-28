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
        lede="Try leaving some boxes in the table empty or changing their numbers. Preview the changes, then save that version as a scenario. Your original file stays intact."
      />
      <StudioSteps current="/lab" />
      <DegradationLab />
    </>
  )
}
