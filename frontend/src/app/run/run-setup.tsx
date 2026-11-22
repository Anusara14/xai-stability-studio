"use client"

import { useMutation, useQuery } from "@tanstack/react-query"
import { Play, TriangleAlert } from "lucide-react"
import Link from "next/link"
import { useRouter } from "next/navigation"

import { ErrorState } from "@/components/kit/states"
import { HistoryTable } from "@/components/studio/history-table"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { api, ApiError } from "@/lib/api"
import { missingSteps, scenarioLabel, toRequest, useDraft } from "@/lib/draft"

function duration(s: number): string {
  if (s < 90) return `about ${Math.max(10, Math.round(s / 10) * 10)} seconds`
  const m = Math.round(s / 60)
  return `about ${m} minute${m === 1 ? "" : "s"}`
}

function Row({ label, href, children }: { label: string; href: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 border-b border-rule py-4 sm:grid-cols-[10rem_minmax(0,1fr)_auto] sm:items-baseline sm:gap-6">
      <dt className="text-sm text-faint">{label}</dt>
      <dd className="text-ink">{children}</dd>
      <dd>
        <Link href={href} className="text-sm text-signal underline-offset-4 hover:underline">
          Change<span className="sr-only"> {label.toLowerCase()}</span>
        </Link>
      </dd>
    </div>
  )
}

export function RunSetup() {
  const d = useDraft()
  const router = useRouter()
  const req = toRequest(d)
  const missing = missingSteps(d)
  const est = useQuery({ queryKey: ["estimate", req], queryFn: () => api.estimate(req!), enabled: !!req })
  const start = useMutation({ mutationFn: () => api.create(req!), onSuccess: (r) => router.push(`/runs/${r.id}`) })
  const t = d.target

  return (
    <div className="flex flex-col gap-12">
      <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,20rem)]">
        <dl className="border-t border-rule">
          <Row label="Dataset" href="/data">
            {d.dataset ? d.dataset.name : <span className="text-faint">Not chosen</span>}
            {d.dataset?.kind === "upload" && t?.column && (
              <span className="block text-sm text-ink-2">
                Target {t.column}
                {t.positive != null ? ` = ${t.positive}` : t.threshold != null ? ` ≥ ${t.threshold}` : ""}
              </span>
            )}
          </Row>
          <Row label="Scenarios" href="/lab">
            {d.scenarios.length ? (
              <ul className="flex flex-col gap-0.5">
                <li className="text-ink-2">Clean baseline (always included)</li>
                {d.scenarios.map((s, i) => (
                  <li key={i}>{scenarioLabel(s)}</li>
                ))}
              </ul>
            ) : (
              <span className="text-faint">None yet</span>
            )}
          </Row>
          <Row label="Models" href="/models">
            {d.models.length ? d.models.join(", ") : <span className="text-faint">None chosen</span>}
          </Row>
          <Row label="Settings" href="/models">
            {d.repeats} repeat{d.repeats === 1 ? "" : "s"}, {d.n_local} test rows explained, {d.lime_samples} LIME samples
            {d.tune ? ", tuned first" : ""}
          </Row>
        </dl>

        <aside className="flex flex-col gap-4 self-start rounded-[var(--radius-panel)] border border-rule p-5">
          <h2 className="text-[length:var(--text-md)] font-semibold">Before you start</h2>
          {missing.length > 0 ? (
            <ul className="flex flex-col gap-2 text-sm text-ink-2">
              {missing.map((m) => (
                <li key={m} className="flex gap-2">
                  <span aria-hidden className="text-warn">
                    •
                  </span>
                  {m}
                </li>
              ))}
            </ul>
          ) : est.isPending ? (
            <Skeleton className="h-16 w-full" />
          ) : est.isError ? (
            <ErrorState title="This setup cannot run">{est.error instanceof ApiError ? est.error.message : "Try again."}</ErrorState>
          ) : (
            <div className="flex flex-col gap-3 text-sm">
              <p className="text-ink">
                {est.data.jobs} training runs, {duration(est.data.seconds)}.
              </p>
              {est.data.warnings.map((w) => (
                <p key={w} className="flex gap-2 text-warn">
                  <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
                  {w}
                </p>
              ))}
              <p className="text-ink-2">You can leave this page while it runs.</p>
            </div>
          )}
          <Button onClick={() => start.mutate()} disabled={!req || est.isError} loading={start.isPending}>
            <Play aria-hidden />
            Start run
          </Button>
          {start.isError && (
            <ErrorState title="The run did not start">{start.error instanceof ApiError ? start.error.message : "Try again."}</ErrorState>
          )}
        </aside>
      </div>

      <section aria-labelledby="hist-h" className="flex flex-col gap-4">
        <h2 id="hist-h" className="text-[length:var(--text-md)] font-semibold">
          Recent runs
        </h2>
        <HistoryTable />
      </section>
    </div>
  )
}
