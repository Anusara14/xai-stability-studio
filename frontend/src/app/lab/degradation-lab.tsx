"use client"

import { useQuery } from "@tanstack/react-query"
import { Plus, X } from "lucide-react"
import Link from "next/link"
import { useDeferredValue, useState } from "react"

import { EmptyState, ErrorState } from "@/components/kit/states"
import { Button, buttonVariants } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { api, ApiError, type Preview, type ScenarioIn } from "@/lib/api"
import { scenarioLabel, setDraft, useDraft } from "@/lib/draft"

/** The study's own scenarios, one click away (S1–S11 of the proposal). */
const PRESETS: { label: string; s: ScenarioIn }[] = [
  { label: "20% missing", s: { missing: 0.2, noise: 0, mechanism: "MCAR", imputer: "median" } },
  { label: "20% noise", s: { missing: 0, noise: 0.2, mechanism: "MCAR", imputer: "median" } },
  { label: "10% + 10%", s: { missing: 0.1, noise: 0.1, mechanism: "MCAR", imputer: "median" } },
  { label: "20% MAR", s: { missing: 0.2, noise: 0, mechanism: "MAR", imputer: "median" } },
]

function same(a: ScenarioIn, b: ScenarioIn): boolean {
  return a.missing === b.missing && a.noise === b.noise && a.mechanism === b.mechanism && a.imputer === b.imputer
}

function show(v: number | string | null): string {
  if (v === null) return "empty"
  return typeof v === "number" ? String(Number(v.toFixed(3))) : v
}

function PreviewTable({ p, showBefore }: { p: Preview; showBefore: boolean }) {
  const rows = showBefore ? p.before : p.after
  return (
    <div className="max-h-[30rem] overflow-auto rounded-[var(--radius-panel)] border border-rule">
      <table className="w-full text-sm">
        <caption className="sr-only">
          {showBefore ? "Training rows before damage" : "Training rows after damage; changed cells are marked"}
        </caption>
        <thead className="sticky top-0 z-[var(--z-raised)] bg-paper-2">
          <tr>
            {p.columns.map((c) => (
              <th key={c} scope="col" className="px-3 py-2 text-left text-xs font-medium whitespace-nowrap text-ink">
                {c}
                {c === p.mar_driver && <span className="ml-1 text-faint">(drives MAR)</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-t border-rule">
              {row.map((v, j) => {
                const changed = !showBefore && p.changed[i]?.[j]
                return (
                  <td
                    key={j}
                    className={`px-3 py-1.5 font-mono text-xs whitespace-nowrap ${
                      changed ? "relative bg-signal-soft text-ink outline outline-1 -outline-offset-1 outline-signal" : "text-ink-2"
                    } ${v === null ? "text-faint italic" : ""}`}
                  >
                    {changed && (
                      <span aria-hidden className="mr-1 text-signal">
                        •
                      </span>
                    )}
                    {v === null ? "empty" : show(v)}
                    {changed && <span className="sr-only"> (changed, was {show(p.before[i][j])})</span>}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function DegradationLab() {
  const draft = useDraft()
  const [missing, setMissing] = useState(20)
  const [noise, setNoise] = useState(0)
  const [mechanism, setMechanism] = useState<"MCAR" | "MAR">("MCAR")
  const [knn, setKnn] = useState(false)
  const [showBefore, setShowBefore] = useState(false)
  const params = useDeferredValue({ missing, noise, mechanism })
  const ds = draft.dataset
  const target = ds?.kind === "upload" ? draft.target : null
  const q = useQuery({
    queryKey: ["preview", ds?.id, target, params],
    queryFn: () =>
      api.preview({ dataset_id: ds!.id, target, missing: params.missing / 100, noise: params.noise / 100, mechanism: params.mechanism }),
    enabled: !!ds && (ds.kind === "benchmark" || !!target?.column),
    placeholderData: (prev) => prev,
  })

  if (!ds) {
    return (
      <EmptyState
        title="Choose a dataset first"
        action={
          <Link href="/data" className={buttonVariants({ variant: "outline" })}>
            Go to datasets
          </Link>
        }
      >
        The lab damages a copy of the training data of the dataset you pick.
      </EmptyState>
    )
  }

  const current: ScenarioIn = {
    missing: missing / 100,
    noise: noise / 100,
    mechanism: missing ? mechanism : "MCAR",
    imputer: knn ? "knn" : "median",
  }
  const canAdd = (missing > 0 || noise > 0) && !draft.scenarios.some((s) => same(s, current)) && draft.scenarios.length < 8
  const add = (s: ScenarioIn) =>
    setDraft((d) => ({ scenarios: d.scenarios.some((x) => same(x, s)) ? d.scenarios : [...d.scenarios, s].slice(0, 8) }))

  return (
    <div className="flex flex-col gap-10">
      <div className="grid gap-10 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]">
        <div className="flex flex-col gap-7">
          <p className="text-sm text-ink-2">
            Dataset: <span className="font-medium text-ink">{ds.name}</span>
          </p>
          <div className="flex flex-col gap-3">
            <div className="flex justify-between text-sm text-ink">
              <span id="miss-l">Missing values</span>
              <span className="font-mono">{missing}%</span>
            </div>
            <Slider
              aria-labelledby="miss-l"
              value={[missing]}
              onValueChange={(v) => setMissing(Number(Array.isArray(v) ? v[0] : v))}
              min={0}
              max={50}
              step={5}
            />
            <p className="text-xs text-faint">Share of training cells removed, then filled in again by the imputer.</p>
          </div>
          <div className="flex flex-col gap-3">
            <div className="flex justify-between text-sm text-ink">
              <span id="noise-l">Noise</span>
              <span className="font-mono">{noise}% of SD</span>
            </div>
            <Slider
              aria-labelledby="noise-l"
              value={[noise]}
              onValueChange={(v) => setNoise(Number(Array.isArray(v) ? v[0] : v))}
              min={0}
              max={50}
              step={5}
            />
            <p className="text-xs text-faint">Gaussian noise on numeric columns only; categories and 0/1 columns are left alone.</p>
          </div>
          <div className="flex flex-col gap-2">
            <span id="mech-l" className="text-sm text-ink">
              How values go missing
            </span>
            <ToggleGroup
              aria-labelledby="mech-l"
              value={[mechanism]}
              onValueChange={(v: string[]) => v.length && setMechanism(v[0] as "MCAR" | "MAR")}
              className="w-fit rounded-[var(--radius-control)] border border-rule p-0.5"
            >
              <ToggleGroupItem value="MCAR" className="h-8 px-3 text-sm">
                At random (MCAR)
              </ToggleGroupItem>
              <ToggleGroupItem value="MAR" className="h-8 px-3 text-sm">
                Depends on a feature (MAR)
              </ToggleGroupItem>
            </ToggleGroup>
          </div>
          <label className="flex items-center justify-between gap-4 text-sm text-ink">
            Fill gaps with KNN (k = 5) instead of the median
            <Switch checked={knn} onCheckedChange={setKnn} />
          </label>
          <Button onClick={() => add(current)} disabled={!canAdd}>
            <Plus aria-hidden />
            Add as scenario
          </Button>
        </div>

        <div className="flex min-w-0 flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-ink-2" aria-live="polite">
              {q.data
                ? `${(q.data.missing_rate * 100).toFixed(1)}% of training cells are now empty. Showing the first ${q.data.after.length} of ${q.data.train_rows.toLocaleString()} rows.`
                : "Building the preview"}
            </p>
            <label className="flex items-center gap-2 text-sm text-ink">
              <Switch checked={showBefore} onCheckedChange={setShowBefore} />
              Show the original rows
            </label>
          </div>
          {q.isPending && <Skeleton className="h-96 w-full rounded-[var(--radius-panel)]" />}
          {q.isError && (
            <ErrorState title="The preview could not be built">{q.error instanceof ApiError ? q.error.message : "Try again."}</ErrorState>
          )}
          {q.data && <PreviewTable p={q.data} showBefore={showBefore} />}
          <p className="text-xs text-faint">Only the training split is damaged. The test set used to score the models stays clean.</p>
        </div>
      </div>

      <section aria-labelledby="sc-h" className="flex flex-col gap-4 border-t border-rule pt-8">
        <h2 id="sc-h" className="text-[length:var(--text-md)] font-semibold">
          Scenarios in this run ({draft.scenarios.length} of 8)
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm text-ink-2">Quick add from the study:</span>
          {PRESETS.map((p) => (
            <Button key={p.label} size="sm" variant="outline" onClick={() => add(p.s)} disabled={draft.scenarios.some((s) => same(s, p.s))}>
              {p.label}
            </Button>
          ))}
        </div>
        {draft.scenarios.length ? (
          <ul className="flex flex-col divide-y divide-rule border-y border-rule">
            {draft.scenarios.map((s, i) => (
              <li key={i} className="flex items-center justify-between gap-3 py-3">
                <span className="text-ink">{scenarioLabel(s)}</span>
                <Button
                  size="icon-sm"
                  variant="ghost"
                  aria-label={`Remove ${scenarioLabel(s)}`}
                  onClick={() => setDraft((d) => ({ scenarios: d.scenarios.filter((_, j) => j !== i) }))}
                >
                  <X aria-hidden />
                </Button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-ink-2">No scenarios yet. Each run also trains on the clean data as its baseline.</p>
        )}
        {draft.scenarios.length > 0 && (
          <Link href="/models" className={`${buttonVariants()} w-fit`}>
            Next: choose models
          </Link>
        )}
      </section>
    </div>
  )
}
