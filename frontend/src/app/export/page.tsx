import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"

import { ExportList } from "./export-list"

export const metadata: Metadata = {
  title: "Report export",
  description: "Download a finished run as a PDF report or as CSV tables, figures and JSON.",
}

export default function ExportPage() {
  return (
    <>
      <PageHeader
        title="Report export"
        lede="Download a finished run as a PDF summary, or as one zip with every CSV table, PNG figure and JSON file. Your uploaded data is never included."
      />
      <ExportList />
    </>
  )
}
