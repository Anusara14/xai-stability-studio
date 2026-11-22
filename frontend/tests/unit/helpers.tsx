import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, type RenderResult } from "@testing-library/react"
import type { ReactElement } from "react"
import { vi } from "vitest"

import { EMPTY_DRAFT, setDraft } from "@/lib/draft"

/** Render with a fresh query client (no retries, so error states show at once). */
export function renderQ(ui: ReactElement): RenderResult {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  return render(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>)
}

export interface Reply {
  status?: number
  body: unknown
}
/** Routes are "METHOD /path" (query string ignored); a function gets the request body. */
export type Routes = Record<string, Reply | ((body: unknown) => Reply)>

/** A fake fetch that answers from `routes`, so tests exercise the real API client and its zod parsing. */
export function mockFetch(routes: Routes): ReturnType<typeof vi.fn> {
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    const u = new URL(url)
    const key = `${init?.method ?? "GET"} ${u.pathname}`
    const route = routes[key]
    if (!route)
      return new Response(JSON.stringify({ detail: `no mock for ${key}` }), {
        status: 404,
        headers: { "content-type": "application/json" },
      })
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : init?.body
    const r = typeof route === "function" ? route(body) : route
    return new Response(JSON.stringify(r.body), { status: r.status ?? 200, headers: { "content-type": "application/json" } })
  })
  vi.stubGlobal("fetch", fn)
  return fn
}

export function resetDraft(): void {
  setDraft(EMPTY_DRAFT)
}

export const BENCHMARKS = [
  {
    id: "breast_cancer",
    title: "Breast Cancer Wisconsin (Diagnostic)",
    rows: 569,
    features: 30,
    categorical: [],
    target_rule: 'Diagnosis == "M"',
    positive_rate: 0.373,
    doi: "10.24432/C5DW2B",
    licence: "CC BY 4.0",
    note: "Many correlated features.",
  },
  {
    id: "heart_disease",
    title: "Heart Disease (Cleveland)",
    rows: 297,
    features: 13,
    categorical: ["cp"],
    target_rule: "num > 0",
    positive_rate: 0.461,
    doi: "10.24432/C52P4X",
    licence: "CC BY 4.0",
    note: "Mixed feature types.",
  },
]

export const COLUMNS = [
  { name: "a", kind: "numeric", missing_pct: 0, unique: 50, values: null },
  { name: "y", kind: "categorical", missing_pct: 0, unique: 2, values: ["no", "yes"] },
  { name: "score", kind: "numeric", missing_pct: 0, unique: 90, values: null },
]

export const PROFILE = {
  id: "breast_cancer",
  name: "Breast Cancer Wisconsin (Diagnostic)",
  rows: 569,
  features: 30,
  missing_pct: 0,
  columns: COLUMNS,
  class_balance: { negative: 357, positive: 212 },
  usable_rows: 569,
}

export const PREVIEW = {
  columns: ["radius", "texture"],
  noised_columns: ["radius"],
  mar_driver: "radius",
  before: [
    [14.1, 19.2],
    [12.5, 17.0],
  ],
  after: [
    [null, 19.2],
    [12.9, 17.0],
  ],
  changed: [
    [true, false],
    [true, false],
  ],
  missing_rate: 0.2,
  train_rows: 398,
}

export function experiment(over: Record<string, unknown> = {}) {
  return {
    id: "e_0123456789abcdef0123456789abcdef",
    status: "done",
    done: 4,
    total: 4,
    error: null,
    estimate_s: 30,
    created_at: "2026-11-22T10:00:00Z",
    updated_at: "2026-11-22T10:01:00Z",
    request: { dataset_id: "breast_cancer", models: ["LR"], scenarios: [{ missing: 0.2 }], repeats: 1 },
    ...over,
  }
}
