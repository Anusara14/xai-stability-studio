"use client"

import { Download, FileText } from "lucide-react"

import { HistoryTable } from "@/components/studio/history-table"
import { api } from "@/lib/api"

/** Finished runs only, each with its two downloads. */
export function ExportList() {
  return (
    <HistoryTable
      onlyDone
      action={(e) => (
        <span className="inline-flex gap-4 whitespace-nowrap">
          <a href={api.pdfUrl(e.id)} download className="inline-flex items-center gap-1.5 text-signal underline-offset-4 hover:underline">
            <FileText aria-hidden className="size-4" /> PDF<span className="sr-only"> report for this run</span>
          </a>
          <a href={api.zipUrl(e.id)} download className="inline-flex items-center gap-1.5 text-signal underline-offset-4 hover:underline">
            <Download aria-hidden className="size-4" /> Zip<span className="sr-only"> of tables and figures for this run</span>
          </a>
        </span>
      )}
    />
  )
}
