"use client"

import { useMutation, useQuery } from "@tanstack/react-query"
import { FileUp } from "lucide-react"
import Link from "next/link"
import { useId, useRef, useState } from "react"

import { ErrorState } from "@/components/kit/states"
import { Button, buttonVariants } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { api, ApiError, type Benchmark, type Column, type Target } from "@/lib/api"
import { setDraft, useDraft } from "@/lib/draft"

function errorText(e: unknown): string {
  return e instanceof ApiError ? e.message : "Something went wrong. Try again."
}

function BenchmarkCards({ items, selected }: { items: Benchmark[]; selected?: string }) {
  return (
    <fieldset>
      <legend className="mb-4 text-[length:var(--text-md)] font-semibold text-ink">Benchmark datasets</legend>
      <div className="grid gap-3 lg:grid-cols-3">
        {items.map((b) => {
          const on = selected === b.id
          return (
            <label
              key={b.id}
              className={`flex cursor-pointer flex-col gap-3 rounded-[var(--radius-panel)] border p-5 transition-[border-color,background-color] duration-[var(--dur-micro)] has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[var(--color-focus)] ${
                on ? "border-signal bg-signal-soft" : "border-rule hover:border-rule-2"
              }`}
            >
              <input
                type="radio"
                name="dataset"
                value={b.id}
                checked={on}
                onChange={() => setDraft({ dataset: { id: b.id, name: b.title, kind: "benchmark", rows: b.rows }, target: null })}
                className="sr-only"
              />
              <span className="font-display font-semibold text-ink">{b.title}</span>
              <span className="text-sm text-ink-2">{b.note}</span>
              <dl className="mt-auto grid grid-cols-3 gap-2 text-xs">
                <div>
                  <dt className="text-faint">Rows</dt>
                  <dd className="font-mono text-ink">{b.rows.toLocaleString()}</dd>
                </div>
                <div>
                  <dt className="text-faint">Features</dt>
                  <dd className="font-mono text-ink">{b.features}</dd>
                </div>
                <div>
                  <dt className="text-faint">Positive</dt>
                  <dd className="font-mono text-ink">{(b.positive_rate * 100).toFixed(0)}%</dd>
                </div>
              </dl>
              <span className="text-xs text-faint">
                Positive when {b.target_rule}. Licence {b.licence}.
              </span>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}

function Dropzone({ onFile, busy }: { onFile: (f: File) => void; busy: boolean }) {
  const input = useRef<HTMLInputElement>(null)
  const id = useId()
  const [over, setOver] = useState(false)
  return (
    <div
      onDragOver={(e) => {
        e.preventDefault()
        setOver(true)
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault()
        setOver(false)
        const f = e.dataTransfer.files[0]
        if (f) onFile(f)
      }}
      className={`flex flex-col items-start gap-3 rounded-[var(--radius-panel)] border border-dashed p-6 transition-[border-color,background-color] duration-[var(--dur-micro)] ${
        over ? "border-signal bg-signal-soft" : "border-control"
      }`}
    >
      <FileUp aria-hidden className="size-5 text-faint" />
      <p className="font-display font-semibold text-ink">Upload your own CSV</p>
      <p className="text-sm text-ink-2">
        Drop a file here or choose one. UTF-8 CSV with a header row; up to 5 MB, 50,000 rows and 100 features. Rows with missing values are
        left out so the baseline is clean.
      </p>
      <input
        id={id}
        ref={input}
        type="file"
        aria-label="CSV file to upload"
        accept=".csv,text/csv"
        className="sr-only"
        onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) onFile(f)
          e.target.value = ""
        }}
      />
      <Button variant="outline" loading={busy} onClick={() => input.current?.click()}>
        {busy ? "Checking the file" : "Choose a CSV file"}
      </Button>
    </div>
  )
}

function TargetPicker({ columns, target }: { columns: Column[]; target: Target | null }) {
  const col = columns.find((c) => c.name === target?.column)
  const listed = col?.values ?? null
  const useThreshold = col && col.kind === "numeric" && !(listed && listed.length === 2)
  return (
    <div className="flex flex-col gap-4">
      <label className="flex flex-col gap-2 text-sm text-ink">
        Target column (what the models predict)
        <select
          value={target?.column ?? ""}
          onChange={(e) => {
            const c = columns.find((x) => x.name === e.target.value)
            const vals = c?.values
            setDraft({
              target: e.target.value
                ? { column: e.target.value, positive: vals && vals.length === 2 ? vals[1] : null, threshold: null }
                : null,
            })
          }}
          className="h-10 rounded-[var(--radius-control)] border border-input bg-paper px-3 text-ink"
        >
          <option value="">Choose a column</option>
          {columns.map((c) => (
            <option key={c.name} value={c.name}>
              {c.name}
            </option>
          ))}
        </select>
      </label>
      {col && listed && !useThreshold && (
        <label className="flex flex-col gap-2 text-sm text-ink">
          Positive class (counted as 1)
          <select
            value={target?.positive ?? ""}
            onChange={(e) => setDraft({ target: { column: col.name, positive: e.target.value, threshold: null } })}
            className="h-10 rounded-[var(--radius-control)] border border-input bg-paper px-3 text-ink"
          >
            <option value="">Choose a value</option>
            {listed.map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </label>
      )}
      {col && useThreshold && (
        <label className="flex flex-col gap-2 text-sm text-ink">
          Threshold: rows with a value at or above it count as positive
          <input
            type="number"
            inputMode="decimal"
            value={target?.threshold ?? ""}
            onChange={(e) =>
              setDraft({ target: { column: col.name, positive: null, threshold: e.target.value === "" ? null : Number(e.target.value) } })
            }
            className="h-10 w-48 rounded-[var(--radius-control)] border border-input bg-paper px-3 font-mono text-ink"
          />
        </label>
      )}
      {col && !listed && !useThreshold && (
        <p className="text-sm text-bad">This column has too many different text values to use as a binary target.</p>
      )}
    </div>
  )
}

function ProfilePanel({ id, target }: { id: string; target: Target | null }) {
  const ready = !target || target.positive != null || target.threshold != null
  const q = useQuery({ queryKey: ["profile", id, target], queryFn: () => api.profile(id, target), enabled: ready })
  if (!ready) return <p className="text-sm text-ink-2">Choose how the target is split to see the class balance.</p>
  if (q.isPending) return <Skeleton className="h-48 w-full rounded-[var(--radius-panel)]" />
  if (q.isError) return <ErrorState title="The profile could not be built">{errorText(q.error)}</ErrorState>
  const p = q.data
  const bal = p.class_balance
  const total = bal ? bal.negative + bal.positive : 0
  return (
    <section aria-labelledby="profile-h" className="flex flex-col gap-5">
      <h2 id="profile-h" className="text-[length:var(--text-md)] font-semibold">
        Profile: {p.name}
      </h2>
      <dl className="flex flex-wrap gap-8">
        {[
          ["Rows", p.rows.toLocaleString()],
          ["Features", String(p.features)],
          ["Missing cells", `${p.missing_pct.toFixed(1)}%`],
          ...(p.usable_rows != null ? [["Usable rows", p.usable_rows.toLocaleString()]] : []),
        ].map(([k, v]) => (
          <div key={k}>
            <dt className="text-xs text-faint">{k}</dt>
            <dd className="font-mono text-ink">{v}</dd>
          </div>
        ))}
      </dl>
      {bal && total > 0 && (
        <div className="flex flex-col gap-2">
          <p className="text-sm text-ink">Class balance</p>
          <div className="flex h-6 overflow-hidden rounded-[var(--radius-control)] border border-rule" aria-hidden>
            <span className="bg-paper-3" style={{ width: `${(bal.negative / total) * 100}%` }} />
            <span className="bg-signal" style={{ width: `${(bal.positive / total) * 100}%` }} />
          </div>
          <p className="text-sm text-ink-2">
            {bal.positive.toLocaleString()} positive ({((bal.positive / total) * 100).toFixed(1)}%) and {bal.negative.toLocaleString()}{" "}
            negative. Models use class weights, not resampling.
          </p>
        </div>
      )}
      <div className="max-h-80 overflow-auto rounded-[var(--radius-panel)] border border-rule">
        <table className="w-full text-sm">
          <caption className="sr-only">Columns</caption>
          <thead className="sticky top-0 bg-paper-2">
            <tr className="text-left">
              <th scope="col" className="px-3 py-2 font-medium text-ink">
                Column
              </th>
              <th scope="col" className="px-3 py-2 font-medium text-ink">
                Type
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium text-ink">
                Missing
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium text-ink">
                Distinct
              </th>
            </tr>
          </thead>
          <tbody>
            {p.columns.map((c) => (
              <tr key={c.name} className="border-t border-rule">
                <th scope="row" className="px-3 py-2 text-left font-normal text-ink">
                  {c.name}
                </th>
                <td className="px-3 py-2 text-ink-2">{c.kind}</td>
                <td className="px-3 py-2 text-right font-mono text-ink">{c.missing_pct.toFixed(1)}%</td>
                <td className="px-3 py-2 text-right font-mono text-ink">{c.unique}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export function DatasetManager() {
  const draft = useDraft()
  const benchmarks = useQuery({ queryKey: ["benchmarks"], queryFn: api.benchmarks })
  const upload = useMutation({
    mutationFn: api.upload,
    onSuccess: (u) => setDraft({ dataset: { id: u.id, name: u.name, kind: "upload", rows: u.rows, columns: u.columns }, target: null }),
  })
  const ds = draft.dataset
  const ready =
    !!ds && (ds.kind === "benchmark" || (!!draft.target?.column && (draft.target.positive != null || draft.target.threshold != null)))

  return (
    <div className="flex flex-col gap-12">
      {benchmarks.isPending && <Skeleton className="h-48 w-full rounded-[var(--radius-panel)]" />}
      {benchmarks.isError && (
        <ErrorState
          title="The benchmark list could not be loaded"
          action={
            <Button variant="outline" onClick={() => benchmarks.refetch()}>
              Try again
            </Button>
          }
        >
          {errorText(benchmarks.error)}
        </ErrorState>
      )}
      {benchmarks.data && <BenchmarkCards items={benchmarks.data} selected={ds?.kind === "benchmark" ? ds.id : undefined} />}

      <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
        <div className="flex flex-col gap-6">
          <Dropzone onFile={(f) => upload.mutate(f)} busy={upload.isPending} />
          <p className="text-sm text-ink-2">
            Need a file?{" "}
            <a href="/sample_patients.csv" download className="font-medium text-signal underline underline-offset-4">
              Download the fictional patient table
            </a>
            . Files you upload are deleted after seven days.
          </p>
          {upload.isError && <ErrorState title="That file was not accepted">{errorText(upload.error)}</ErrorState>}
          {ds?.kind === "upload" && ds.columns && (
            <div className="flex flex-col gap-3">
              <p className="text-sm text-ink">
                Uploaded <span className="font-medium">{ds.name}</span>: {ds.rows.toLocaleString()} rows.
              </p>
              <TargetPicker columns={ds.columns} target={draft.target} />
            </div>
          )}
        </div>
        <div>
          {ds ? (
            <ProfilePanel id={ds.id} target={ds.kind === "upload" ? draft.target : null} />
          ) : (
            <p className="text-sm text-ink-2">Choose a benchmark or upload a file to see its profile here.</p>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4 border-t border-rule pt-6">
        {ready ? (
          <Link href="/lab" className={buttonVariants()}>
            Next: degrade the data
          </Link>
        ) : (
          <p className="text-sm text-ink-2">Choose a dataset{ds?.kind === "upload" ? " and its target" : ""} to continue.</p>
        )}
      </div>
    </div>
  )
}
