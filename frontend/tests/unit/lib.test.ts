import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { api, ApiError } from "@/lib/api"
import { EMPTY_DRAFT, missingSteps, resetDraft, scenarioLabel, setDraft, toRequest, type Draft } from "@/lib/draft"
import { fmt, scenarioName, seriesVar } from "@/lib/study"

describe("study helpers", () => {
  it("names scenarios in plain words", () => {
    expect(scenarioName("S3_miss20")).toBe("20% missing")
    expect(scenarioName("C1_miss20")).toBe("20% missing")
    expect(scenarioName("C2_miss10_noise10")).toBe("10% missing + 10% noise")
    expect(scenarioName("C3_miss20_MAR_KNN")).toBe("20% missing (MAR, KNN)")
    expect(scenarioName("odd_id")).toBe("odd id")
  })
  it("keeps colour fixed per configuration and model", () => {
    expect(seriesVar("LR-coef")).toBe("var(--series-1)")
    expect(seriesVar("LR")).toBe("var(--series-1)")
    expect(seriesVar("XGB-LIME")).toBe("var(--series-7)")
    expect(seriesVar("unknown")).toBe("var(--color-faint)")
  })
  it("formats readouts", () => {
    expect(fmt.ratio(22.24)).toBe("22.2×")
    expect(fmt.p(0.0001)).toBe("p < 0.001")
    expect(fmt.p(0.0312)).toBe("p = 0.031")
    expect(fmt.rho(0.95173)).toBe("0.952")
  })
})

describe("draft", () => {
  beforeEach(() => resetDraft())
  const ready: Draft = {
    ...EMPTY_DRAFT,
    dataset: { id: "heart_disease", name: "Heart", kind: "benchmark", rows: 297 },
    scenarios: [{ missing: 0.2, noise: 0, mechanism: "MCAR", imputer: "median" }],
  }
  it("lists what is missing, in order", () => {
    expect(missingSteps(EMPTY_DRAFT)).toEqual(["Choose a dataset", "Add at least one degradation scenario"])
    expect(missingSteps({ ...ready, dataset: { ...ready.dataset!, kind: "upload", id: "u_x" } })).toEqual(["Choose a target column"])
    expect(missingSteps({ ...ready, models: [] })).toEqual(["Choose at least one model"])
    expect(missingSteps(ready)).toEqual([])
  })
  it("builds the API request only when ready, dropping the target for benchmarks", () => {
    expect(toRequest(EMPTY_DRAFT)).toBeNull()
    const r = toRequest({ ...ready, target: { column: "x" } })
    expect(r).toMatchObject({ dataset_id: "heart_disease", target: null, repeats: 3, models: ["LR", "DT", "EBM", "RF", "XGB"] })
  })
  it("labels scenarios", () => {
    expect(scenarioLabel({ missing: 0.2, noise: 0.1, mechanism: "MAR", imputer: "knn" })).toBe(
      "20% missing (MAR) + 10% noise + KNN imputation",
    )
  })
  it("persists to localStorage and survives storage errors", () => {
    setDraft({ repeats: 5 })
    expect(JSON.parse(localStorage.getItem("xss-draft-v1")!).repeats).toBe(5)
    const spy = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("quota")
    })
    expect(() => setDraft((d) => ({ repeats: d.repeats - 1 }))).not.toThrow()
    spy.mockRestore()
  })
})

describe("api client", () => {
  afterEach(() => vi.unstubAllGlobals())
  const reply = (status: number, body: unknown) =>
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })),
    )

  it("returns validated data", async () => {
    reply(200, { jobs: 6, seconds: 50, warnings: [] })
    await expect(api.estimate({} as never)).resolves.toEqual({ jobs: 6, seconds: 50, warnings: [] })
  })
  it("surfaces the server's plain-language detail", async () => {
    reply(400, { detail: "Only .csv files are accepted." })
    await expect(api.benchmarks()).rejects.toMatchObject({ message: "Only .csv files are accepted.", status: 400 })
  })
  it("turns validation errors into a field message", async () => {
    reply(422, { detail: [{ loc: ["body", "repeats"], msg: "Input should be less than or equal to 5" }] })
    await expect(api.benchmarks()).rejects.toThrow("repeats: Input should be less than or equal to 5")
  })
  it("explains an unreachable API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("fetch failed"))),
    )
    const err = await api.benchmarks().catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).status).toBe(0)
    expect((err as ApiError).message).toContain("not reachable")
  })
  it("rejects responses that do not match the schema", async () => {
    reply(200, { jobs: "six" })
    await expect(api.estimate({} as never)).rejects.toThrow()
  })
  it("builds encoded URLs", () => {
    expect(api.pdfUrl("e_1")).toMatch(/\/api\/experiments\/e_1\/report\.pdf$/)
  })
})
