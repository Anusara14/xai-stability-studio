import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { StudioSteps } from "@/components/studio/steps"

import { RunSetup } from "./run-setup"

export const metadata: Metadata = {
  title: "Run experiment",
  description: "Review the setup and time estimate, then start a stability run.",
}

export default function RunPage() {
  return (
    <>
      <PageHeader
        title="Run experiment"
        lede="Check the setup and the time estimate, then start. The run continues on the server if you leave this page."
      />
      <StudioSteps current="/run" />
      <RunSetup />
    </>
  )
}
