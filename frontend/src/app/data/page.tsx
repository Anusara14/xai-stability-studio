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
        lede="Choose a table for your experiment. You can use one of the three study datasets or upload a CSV, a spreadsheet saved as plain text."
      />
      <StudioSteps current="/data" />
      <DatasetManager />
    </>
  )
}
