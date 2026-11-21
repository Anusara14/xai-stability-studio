import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"
import { StudioSteps } from "@/components/studio/steps"

import { DatasetManager } from "./dataset-manager"

export const metadata: Metadata = { title: "Datasets", description: "Choose a benchmark dataset or upload your own CSV." }

export default function DataPage() {
  return (
    <>
      <PageHeader
        title="Datasets"
        lede="Start from one of the three benchmarks, or upload a CSV of your own. Uploaded files are used only for your runs and are deleted after 7 days."
      />
      <StudioSteps current="/data" />
      <DatasetManager />
    </>
  )
}
