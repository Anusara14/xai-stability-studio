/**
 * Typed client for the XAI Stability Studio API. Every response is validated with zod at the
 * boundary; errors surface the server's plain-language `detail` message.
 */
import { z } from "zod"

// No eval-compiled parsers: zod probes `new Function`, which the CSP (rightly) blocks.
z.config({ jitless: true })

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "")

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
    this.name = "ApiError"
  }
}

function detailOf(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const d = (body as { detail: unknown }).detail
    if (typeof d === "string") return d
    if (Array.isArray(d) && d.length) {
      const first = d[0] as { msg?: string; loc?: unknown[] }
      const field = Array.isArray(first.loc) ? first.loc.slice(1).join(".") : ""
      return `${field ? `${field}: ` : ""}${(first.msg ?? "invalid value").replace(/^Value error, /, "")}`
    }
  }
  if (status === 0) return "The Studio API is not reachable. Start it with `make api` and try again."
  return `The request failed (HTTP ${status}).`
}

async function request<T>(path: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, init)
  } catch {
    throw new ApiError(detailOf(null, 0), 0)
  }
  const body: unknown = res.headers.get("content-type")?.includes("json") ? await res.json() : null
  if (!res.ok) throw new ApiError(detailOf(body, res.status), res.status)
  return schema.parse(body)
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
})

// ---------------------------------------------------------------- schemas
export const Column = z.object({
  name: z.string(),
  kind: z.enum(["numeric", "categorical"]),
  missing_pct: z.number(),
  unique: z.number(),
  values: z.array(z.string()).nullable().optional(),
})
export const Benchmark = z.object({
  id: z.string(),
  title: z.string(),
  rows: z.number(),
  features: z.number(),
  categorical: z.array(z.string()),
  target_rule: z.string(),
  positive_rate: z.number(),
  doi: z.string(),
  licence: z.string(),
  note: z.string(),
})
export const Upload = z.object({ id: z.string(), name: z.string(), rows: z.number(), columns: z.array(Column) })
export const Profile = z.object({
  id: z.string(),
  name: z.string(),
  rows: z.number(),
  features: z.number(),
  missing_pct: z.number(),
  columns: z.array(Column),
  class_balance: z.object({ negative: z.number(), positive: z.number() }).optional(),
  usable_rows: z.number().optional(),
})
const Cell = z.union([z.number(), z.string(), z.null()])
export const Preview = z.object({
  columns: z.array(z.string()),
  noised_columns: z.array(z.string()),
  mar_driver: z.string().nullable(),
  before: z.array(z.array(Cell)),
  after: z.array(z.array(Cell)),
  changed: z.array(z.array(z.boolean())),
  missing_rate: z.number(),
  train_rows: z.number(),
})
export const Estimate = z.object({ jobs: z.number(), seconds: z.number(), warnings: z.array(z.string()) })
export const JobStatus = z.enum(["queued", "running", "cancelling", "cancelled", "done", "failed"])
export const Experiment = z.object({
  id: z.string(),
  status: JobStatus,
  done: z.number(),
  total: z.number(),
  error: z.string().nullable(),
  estimate_s: z.number().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
  request: z.record(z.string(), z.unknown()),
})
export const Created = z.object({ id: z.string(), status: JobStatus, estimate: Estimate })
export const Progress = z.object({
  status: JobStatus,
  done: z.number(),
  total: z.number(),
  error: z.string().nullable(),
  estimate_s: z.number().nullable(),
})

export type Benchmark = z.infer<typeof Benchmark>
export type Column = z.infer<typeof Column>
export type Upload = z.infer<typeof Upload>
export type Profile = z.infer<typeof Profile>
export type Preview = z.infer<typeof Preview>
export type Estimate = z.infer<typeof Estimate>
export type Experiment = z.infer<typeof Experiment>
export type JobStatus = z.infer<typeof JobStatus>
export type Progress = z.infer<typeof Progress>

export type ModelId = "LR" | "DT" | "EBM" | "RF" | "XGB"
export interface Target {
  column: string
  positive?: string | null
  threshold?: number | null
}
export interface ScenarioIn {
  missing: number
  noise: number
  mechanism: "MCAR" | "MAR"
  imputer: "median" | "knn"
}
export interface ExperimentIn {
  dataset_id: string
  target?: Target | null
  models: ModelId[]
  scenarios: ScenarioIn[]
  repeats: number
  n_local: number
  lime_samples: number
  tune: boolean
}

// ---------------------------------------------------------------- calls
export const api = {
  benchmarks: () => request("/api/datasets", z.array(Benchmark)),
  upload: (file: File) => {
    const fd = new FormData()
    fd.append("file", file)
    return request("/api/datasets/upload", Upload, { method: "POST", body: fd })
  },
  profile: (id: string, target?: Target | null) => {
    const q = new URLSearchParams()
    if (target?.column) q.set("target", target.column)
    if (target?.positive != null) q.set("positive", target.positive)
    if (target?.threshold != null) q.set("threshold", String(target.threshold))
    const qs = q.toString()
    return request(`/api/datasets/${encodeURIComponent(id)}/profile${qs ? `?${qs}` : ""}`, Profile)
  },
  preview: (body: {
    dataset_id: string
    target?: Target | null
    missing: number
    noise: number
    mechanism: "MCAR" | "MAR"
    n_rows?: number
  }) => request("/api/degrade/preview", Preview, json(body)),
  estimate: (body: ExperimentIn) => request("/api/experiments/estimate", Estimate, json(body)),
  create: (body: ExperimentIn) => request("/api/experiments", Created, json(body)),
  history: () => request("/api/experiments", z.array(Experiment)),
  status: (id: string) => request(`/api/experiments/${encodeURIComponent(id)}`, Experiment),
  cancel: (id: string) =>
    request(`/api/experiments/${encodeURIComponent(id)}`, z.object({ id: z.string(), status: z.string() }), { method: "DELETE" }),
  results: (id: string) =>
    request(
      `/api/experiments/${encodeURIComponent(id)}/results`,
      z.object({ summary: z.unknown(), findings: z.unknown(), explanations: z.unknown(), instances: z.unknown() }),
    ),
  eventsUrl: (id: string) => `${API_URL}/api/experiments/${encodeURIComponent(id)}/events`,
  pdfUrl: (id: string) => `${API_URL}/api/experiments/${encodeURIComponent(id)}/report.pdf`,
  zipUrl: (id: string) => `${API_URL}/api/experiments/${encodeURIComponent(id)}/export.zip`,
}

export const TERMINAL: readonly JobStatus[] = ["done", "failed", "cancelled"]
