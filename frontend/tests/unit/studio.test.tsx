import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { DatasetManager } from "@/app/data/dataset-manager"
import { ExportList } from "@/app/export/export-list"
import { DegradationLab } from "@/app/lab/degradation-lab"
import { ModelPicker } from "@/app/models/model-picker"
import { RunSetup } from "@/app/run/run-setup"
import { HistoryTable } from "@/components/studio/history-table"
import { JobStatusChip } from "@/components/studio/job-status"
import { StudioSteps } from "@/components/studio/steps"
import { api, ApiError } from "@/lib/api"
import { setDraft } from "@/lib/draft"

import { BENCHMARKS, COLUMNS, experiment, mockFetch, PREVIEW, PROFILE, renderQ, resetDraft } from "./helpers"

const nav = vi.hoisted(() => ({ push: vi.fn() }))
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: nav.push, replace: vi.fn() }),
  usePathname: () => "/lab",
  useSearchParams: () => new URLSearchParams(),
}))

beforeEach(() => {
  resetDraft()
  nav.push.mockReset()
})

const benchmarkDraft = () =>
  setDraft({ dataset: { id: "breast_cancer", name: "Breast Cancer Wisconsin (Diagnostic)", kind: "benchmark", rows: 569 } })

describe("DatasetManager", () => {
  it("lists benchmarks, selects one and shows its profile", async () => {
    mockFetch({ "GET /api/datasets": { body: BENCHMARKS }, "GET /api/datasets/breast_cancer/profile": { body: PROFILE } })
    renderQ(<DatasetManager />)
    await userEvent.click(await screen.findByRole("radio", { name: /Breast Cancer/ }))
    expect(await screen.findByRole("heading", { name: /Profile: Breast Cancer/ })).toBeInTheDocument()
    expect(screen.getByText(/212 positive \(37\.3%\)/)).toBeInTheDocument()
    expect(screen.getByRole("link", { name: "Next: degrade the data" })).toHaveAttribute("href", "/lab")
  })

  it("uploads a CSV, then asks for the target and its positive class", async () => {
    mockFetch({
      "GET /api/datasets": { body: BENCHMARKS },
      "POST /api/datasets/upload": { body: { id: "u_" + "a".repeat(32), name: "mine.csv", rows: 120, columns: COLUMNS } },
      [`GET /api/datasets/u_${"a".repeat(32)}/profile`]: { body: { ...PROFILE, id: "u_x", name: "mine.csv" } },
    })
    renderQ(<DatasetManager />)
    await userEvent.upload(screen.getByLabelText("CSV file to upload"), new File(["a,y\n1,no"], "mine.csv", { type: "text/csv" }))
    expect(await screen.findByText(/Uploaded/)).toBeInTheDocument()
    expect(screen.getByText(/Choose a dataset and its target to continue/)).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText(/Target column/), "y")
    expect(screen.getByLabelText(/Positive class/)).toHaveValue("yes") // second of two values is the default
    expect(await screen.findByRole("link", { name: "Next: degrade the data" })).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText(/Target column/), "score")
    expect(screen.getByLabelText(/Threshold/)).toBeInTheDocument()
  })

  it("shows the server's message when the benchmark list fails", async () => {
    mockFetch({ "GET /api/datasets": { status: 500, body: { detail: "Database is down." } } })
    renderQ(<DatasetManager />)
    expect(await screen.findByText("Database is down.")).toBeInTheDocument()
  })
})

describe("DegradationLab", () => {
  it("asks for a dataset first", () => {
    renderQ(<DegradationLab />)
    expect(screen.getByText("Choose a dataset first")).toBeInTheDocument()
  })

  it("previews the damage, marks changed cells and adds scenarios", async () => {
    benchmarkDraft()
    mockFetch({ "POST /api/degrade/preview": { body: PREVIEW } })
    renderQ(<DegradationLab />)
    expect(await screen.findByText(/20\.0% of training cells are now empty/)).toBeInTheDocument()
    expect(screen.getAllByText(/changed, was/)).toHaveLength(2)
    expect(screen.getByText("(drives MAR)")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "20% noise" }))
    await userEvent.click(screen.getByRole("button", { name: "Add as scenario" }))
    const list = screen.getByRole("list")
    expect(within(list).getAllByRole("listitem")).toHaveLength(2)
    await userEvent.click(within(list).getAllByRole("button", { name: /Remove/ })[0])
    expect(within(screen.getByRole("list")).getAllByRole("listitem")).toHaveLength(1)
    await userEvent.click(screen.getByRole("switch", { name: /Show the original rows/ }))
    expect(screen.queryAllByText(/changed, was/)).toHaveLength(0)
  })
})

describe("ModelPicker", () => {
  it("toggles models and blocks the next step when none is chosen", async () => {
    renderQ(<ModelPicker />)
    const boxes = screen.getAllByRole("checkbox")
    expect(boxes).toHaveLength(5)
    for (const b of boxes) fireEvent.click(b)
    expect(screen.getByText("Choose at least one model.")).toBeInTheDocument()
    fireEvent.click(boxes[0])
    expect(screen.getByRole("link", { name: "Next: review and run" })).toBeInTheDocument()
    await userEvent.click(screen.getByRole("switch"))
    expect(screen.getByRole("switch")).toBeChecked()
  })
})

describe("RunSetup", () => {
  it("lists what is missing before a run can start", () => {
    mockFetch({ "GET /api/experiments": { body: [] } })
    renderQ(<RunSetup />)
    expect(screen.getByText("Choose a dataset")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Start run" })).toBeDisabled()
  })

  it("estimates the run and starts it", async () => {
    benchmarkDraft()
    setDraft({ scenarios: [{ missing: 0.2, noise: 0, mechanism: "MCAR", imputer: "median" }], models: ["LR"], repeats: 1 })
    const fetch = mockFetch({
      "GET /api/experiments": { body: [experiment()] },
      "POST /api/experiments/estimate": { body: { jobs: 2, seconds: 40, warnings: ["LIME is slow."] } },
      "POST /api/experiments": { body: { id: "e_new", status: "queued", estimate: { jobs: 2, seconds: 40, warnings: [] } } },
    })
    renderQ(<RunSetup />)
    expect(await screen.findByText("2 training runs, about 40 seconds.")).toBeInTheDocument()
    expect(screen.getByText("LIME is slow.")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Start run" }))
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/runs/e_new"))
    const sent = JSON.parse(
      String(fetch.mock.calls.find((c) => String(c[0]).endsWith("/api/experiments") && c[1]?.method === "POST")?.[1]?.body),
    )
    expect(sent).toMatchObject({ dataset_id: "breast_cancer", models: ["LR"], repeats: 1 })
  })

  it("explains why a setup cannot run", async () => {
    benchmarkDraft()
    setDraft({ scenarios: [{ missing: 0.2, noise: 0, mechanism: "MCAR", imputer: "median" }] })
    mockFetch({
      "GET /api/experiments": { body: [] },
      "POST /api/experiments/estimate": { status: 422, body: { detail: [{ loc: ["body", "repeats"], msg: "Value error, too many" }] } },
    })
    renderQ(<RunSetup />)
    expect(await screen.findByText("repeats: too many")).toBeInTheDocument()
  })
})

describe("History and export", () => {
  it("lists runs with their status and links", async () => {
    mockFetch({
      "GET /api/experiments": { body: [experiment(), experiment({ id: "e_2", status: "failed", request: { dataset_id: "u_x" } })] },
    })
    renderQ(<HistoryTable />)
    expect(await screen.findByText("breast cancer")).toBeInTheDocument()
    expect(screen.getByText("Uploaded CSV")).toBeInTheDocument()
  })

  it("offers the PDF and zip of finished runs only", async () => {
    mockFetch({ "GET /api/experiments": { body: [experiment(), experiment({ id: "e_2", status: "running" })] } })
    renderQ(<ExportList />)
    const pdf = await screen.findAllByRole("link", { name: /PDF/ })
    expect(pdf).toHaveLength(1)
    expect(pdf[0]).toHaveAttribute("href", api.pdfUrl(experiment().id))
  })

  it("says so when there is no history", async () => {
    mockFetch({ "GET /api/experiments": { body: [] } })
    renderQ(<HistoryTable />)
    expect(await screen.findByText(/No runs yet|no runs/i)).toBeInTheDocument()
  })
})

describe("Small studio parts", () => {
  it("shows every job status in words", () => {
    for (const s of ["queued", "running", "cancelling", "cancelled", "done", "failed"] as const) {
      const { unmount } = renderQ(<JobStatusChip status={s} />)
      expect(document.body.textContent?.length).toBeGreaterThan(0)
      unmount()
    }
  })

  it("marks the current step", () => {
    renderQ(<StudioSteps current="/models" />)
    expect(screen.getByRole("link", { name: /Models/ })).toHaveAttribute("aria-current", "step")
  })

  it("turns network failures into a plain message", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")))
    await expect(api.benchmarks()).rejects.toThrow(ApiError)
    await expect(api.benchmarks()).rejects.toThrow(/not reachable/)
  })
})
