import { act, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { newerProgress, RunView } from "@/app/runs/[id]/run-dashboard"
import explanations from "@/data/study/explanations.json"
import findings from "@/data/study/findings.json"
import summary from "@/data/study/summary.json"

import { experiment, mockFetch, renderQ } from "./helpers"

const ID = "e_0123456789abcdef0123456789abcdef"

/** A controllable EventSource: tests push progress events by hand. */
class FakeEventSource {
  static last: FakeEventSource | null = null
  handlers: Record<string, (e: MessageEvent<string>) => void> = {}
  closed = false
  constructor(readonly url: string) {
    FakeEventSource.last = this
  }
  addEventListener(type: string, fn: (e: MessageEvent<string>) => void): void {
    this.handlers[type] = fn
  }
  close(): void {
    this.closed = true
  }
  emit(data: unknown): void {
    this.handlers.progress?.({ data: JSON.stringify(data) } as MessageEvent<string>)
  }
}

const ds = Object.keys(explanations)[0] as keyof typeof explanations
const ex = explanations[ds]
const results = {
  summary,
  findings,
  explanations: { [ds]: ex },
  instances: {
    features: ex.features,
    rows: ex.local.instances.map((index, k) => ({ index, label: k % 2, values: ex.features.map((_, j) => j + k) })),
  },
}

beforeEach(() => vi.stubGlobal("EventSource", FakeEventSource))
afterEach(() => vi.unstubAllGlobals())

describe("Run dashboard", () => {
  it("follows live progress to completion, then shows the results", async () => {
    vi.stubGlobal("EventSource", FakeEventSource)
    mockFetch({
      [`GET /api/experiments/${ID}`]: { body: experiment({ status: "running", done: 1, total: 4 }) },
      [`GET /api/experiments/${ID}/results`]: { body: results },
    })
    renderQ(<RunView id={ID} />)
    expect(await screen.findByText(/1 of 4 training runs finished/)).toBeInTheDocument()
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "1")
    act(() => FakeEventSource.last!.emit({ status: "running", done: 3, total: 4, error: null, estimate_s: 30 }))
    expect(await screen.findByText(/3 of 4 training runs finished/)).toBeInTheDocument()
    act(() => FakeEventSource.last!.emit({ status: "done", done: 4, total: 4, error: null, estimate_s: 30 }))
    expect(FakeEventSource.last!.closed).toBe(true)
    expect(await screen.findByRole("link", { name: "Download PDF report" })).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Explanation comparison" })).toBeInTheDocument()
    await userEvent.click(screen.getAllByRole("radio")[1]) // a single test row instead of the whole model
    expect(screen.getAllByText(/#1/).length).toBeGreaterThan(0)
  })

  it("can cancel a running job", async () => {
    vi.stubGlobal("EventSource", FakeEventSource)
    const fetch = mockFetch({
      [`GET /api/experiments/${ID}`]: { body: experiment({ status: "running", done: 0, total: 4 }) },
      [`DELETE /api/experiments/${ID}`]: { body: { id: ID, status: "cancelling" } },
    })
    renderQ(<RunView id={ID} />)
    await userEvent.click(await screen.findByRole("button", { name: "Cancel run" }))
    await waitFor(() => expect(fetch.mock.calls.some((c) => c[1]?.method === "DELETE")).toBe(true))
  })

  it("explains a failed run and a cancelled run", async () => {
    mockFetch({ [`GET /api/experiments/${ID}`]: { body: experiment({ status: "failed", error: "Out of memory." }) } })
    const { unmount } = renderQ(<RunView id={ID} />)
    expect(await screen.findByText("The run failed")).toBeInTheDocument()
    unmount()
    mockFetch({ [`GET /api/experiments/${ID}`]: { body: experiment({ status: "cancelled", done: 2, total: 4 }) } })
    renderQ(<RunView id={ID} />)
    expect(await screen.findByText(/It stopped after 2 of 4 training runs/)).toBeInTheDocument()
  })

  it("reports an unknown run and unreadable results", async () => {
    mockFetch({ [`GET /api/experiments/${ID}`]: { status: 404, body: { detail: "Experiment not found." } } })
    const { unmount } = renderQ(<RunView id={ID} />)
    expect(await screen.findByText("Experiment not found.")).toBeInTheDocument()
    unmount()
    mockFetch({
      [`GET /api/experiments/${ID}`]: { body: experiment() },
      [`GET /api/experiments/${ID}/results`]: { body: { summary: {}, findings: {}, explanations: {}, instances: null } },
    })
    renderQ(<RunView id={ID} />)
    expect(await screen.findByText("These results are in an unexpected format")).toBeInTheDocument()
  })
})

describe("newerProgress", () => {
  const at = (status: "running" | "done", done: number) => ({ status, done, total: 4, error: null, estimate_s: null })
  it("keeps whichever source is further along, and a finished state always wins", () => {
    expect(newerProgress(null, at("running", 1))).toEqual(at("running", 1))
    expect(newerProgress(at("running", 3), at("running", 1)).done).toBe(3)
    expect(newerProgress(at("running", 0), at("running", 2)).done).toBe(2) // the stream is held back by a proxy
    expect(newerProgress(at("running", 3), at("done", 4)).status).toBe("done")
  })
})
