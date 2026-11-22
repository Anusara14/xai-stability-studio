"use client"

import { useQuery } from "@tanstack/react-query"
import Link from "next/link"

import { EmptyState, ErrorState } from "@/components/kit/states"
import { Button, buttonVariants } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { api, ApiError, TERMINAL, type Experiment } from "@/lib/api"

import { JobStatusChip } from "./job-status"

function datasetOf(e: Experiment): string {
  const id = String(e.request.dataset_id ?? "")
  return id.startsWith("u_") ? "Uploaded CSV" : id.replaceAll("_", " ")
}

interface HistoryTableProps {
  onlyDone?: boolean
  action?: (e: Experiment) => React.ReactNode
}

/** Recent runs, refreshed every few seconds while any of them is still working. */
export function HistoryTable({ onlyDone = false, action }: HistoryTableProps) {
  const q = useQuery({
    queryKey: ["history"],
    queryFn: api.history,
    refetchInterval: (query) => ((query.state.data ?? []).some((e) => !TERMINAL.includes(e.status)) ? 4000 : false),
  })
  if (q.isPending) return <Skeleton className="h-40 w-full rounded-[var(--radius-panel)]" />
  if (q.isError)
    return (
      <ErrorState
        title="Run history is unavailable"
        action={
          <Button variant="outline" onClick={() => q.refetch()}>
            Try again
          </Button>
        }
      >
        {q.error instanceof ApiError ? q.error.message : "Try again."}
      </ErrorState>
    )
  const rows = onlyDone ? q.data.filter((e) => e.status === "done") : q.data
  if (!rows.length)
    return (
      <EmptyState
        title={onlyDone ? "No finished runs yet" : "No runs yet"}
        action={
          <Link href="/data" className={buttonVariants({ variant: "outline" })}>
            Set up a run
          </Link>
        }
      >
        Pick a dataset, add a degradation scenario and choose models; finished runs appear here.
      </EmptyState>
    )
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[40rem] text-sm">
        <caption className="sr-only">Recent runs</caption>
        <thead>
          <tr className="border-b border-rule-2 text-left">
            <th scope="col" className="py-2 pr-4 font-medium text-ink">
              Started
            </th>
            <th scope="col" className="py-2 pr-4 font-medium text-ink">
              Dataset
            </th>
            <th scope="col" className="py-2 pr-4 font-medium text-ink">
              Status
            </th>
            <th scope="col" className="py-2 pr-4 text-right font-medium text-ink">
              Progress
            </th>
            <th scope="col" className="py-2 font-medium text-ink">
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((e) => (
            <tr key={e.id} className="border-b border-rule">
              <td className="py-3 pr-4 whitespace-nowrap text-ink-2">
                <time dateTime={e.created_at}>{new Date(e.created_at).toLocaleString()}</time>
              </td>
              <td className="py-3 pr-4 text-ink capitalize">{datasetOf(e)}</td>
              <td className="py-3 pr-4">
                <JobStatusChip status={e.status} />
              </td>
              <td className="py-3 pr-4 text-right font-mono text-ink">
                {e.done}/{e.total}
              </td>
              <td className="py-3 text-right">
                {action ? (
                  action(e)
                ) : (
                  <Link href={`/runs/${e.id}`} className="text-signal underline-offset-4 hover:underline">
                    Open
                  </Link>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
