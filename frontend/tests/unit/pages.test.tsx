import { act, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import DataPage from "@/app/data/page"
import DesignPage from "@/app/design/page"
import ExportPage from "@/app/export/page"
import { FindingsTabs } from "@/app/findings/findings-tabs"
import LabPage from "@/app/lab/page"
import MethodsPage from "@/app/methods/page"
import ModelsPage from "@/app/models/page"
import OverviewPage from "@/app/page"
import RunPage from "@/app/run/page"
import RunsPage from "@/app/runs/page"
import { BarList } from "@/components/charts/bar-list"
import { Frontier } from "@/components/charts/frontier"
import { ChartSkeleton, EmptyState, ErrorState } from "@/components/kit/states"
import { AppShell } from "@/components/shell/app-shell"
import { ThemeToggle } from "@/components/shell/theme-toggle"
import { summary } from "@/lib/study"

import { BENCHMARKS, mockFetch, renderQ } from "./helpers"

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/findings",
  useSearchParams: () => new URLSearchParams(),
}))

describe("Overview", () => {
  it("leads with the study's headline numbers from summary.json", () => {
    renderQ(<OverviewPage />)
    expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument()
    expect(screen.getAllByText(new RegExp(summary.rq2.ranking[0].cfg)).length).toBeGreaterThan(0)
    expect(screen.getByRole("link", { name: /Read the findings/i })).toHaveAttribute("href", "/findings")
  })
})

describe("Findings", () => {
  it("opens on the stability tab and switches tabs, updating the URL", async () => {
    const replace = vi.spyOn(window.history, "replaceState")
    renderQ(<FindingsTabs />)
    expect(screen.getByRole("tab", { name: "RQ2 Stability" })).toHaveAttribute("aria-selected", "true")
    for (const name of ["RQ1 Performance", "RQ3 Decoupling", "RQ4 Trade-off", "Hypotheses"]) {
      await userEvent.click(screen.getByRole("tab", { name }))
      expect(screen.getByRole("tab", { name })).toHaveAttribute("aria-selected", "true")
      expect(screen.getByRole("heading", { level: 2, name })).toBeInTheDocument()
    }
    expect(replace).toHaveBeenLastCalledWith(null, "", "/findings?tab=hypotheses")
  })

  it("starts on the tab named in the link and ignores unknown tabs", () => {
    const { unmount } = renderQ(<FindingsTabs initial="hypotheses" />)
    expect(screen.getByRole("tab", { name: "Hypotheses" })).toHaveAttribute("aria-selected", "true")
    unmount()
    renderQ(<FindingsTabs initial="nonsense" />)
    expect(screen.getByRole("tab", { name: "RQ2 Stability" })).toHaveAttribute("aria-selected", "true")
  })

  it("switches the damage type on the stability tab", async () => {
    renderQ(<FindingsTabs />)
    await userEvent.click(screen.getByRole("button", { name: "Noise" }))
    expect(screen.getByRole("heading", { name: /Explanation stability: noise/i })).toBeInTheDocument()
  })
})

describe("Static and studio pages render their heading", () => {
  const pages: [string, () => React.ReactElement][] = [
    ["Methods", () => <MethodsPage />],
    ["Design", () => <DesignPage />],
    ["Datasets", () => <DataPage />],
    ["Lab", () => <LabPage />],
    ["Models", () => <ModelsPage />],
    ["Run", () => <RunPage />],
    ["Runs", () => <RunsPage />],
    ["Export", () => <ExportPage />],
  ]
  for (const [name, page] of pages) {
    it(name, () => {
      mockFetch({ "GET /api/datasets": { body: BENCHMARKS }, "GET /api/experiments": { body: [] } })
      renderQ(page())
      expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument()
    })
  }
})

describe("Shell", () => {
  it("has a skip link, both navigations and a working theme switch", async () => {
    renderQ(
      <AppShell>
        <p>content</p>
      </AppShell>,
    )
    expect(screen.getByRole("link", { name: "Skip to content" })).toHaveAttribute("href", "#main")
    expect(screen.getAllByRole("link", { name: "Research findings" })[0]).toHaveAttribute("aria-current", "page")
    await userEvent.click(screen.getByRole("button", { name: "Open navigation" }))
    expect(await screen.findByRole("dialog")).toBeInTheDocument()
  })

  it("toggles the theme and remembers it", async () => {
    document.documentElement.dataset.theme = "light"
    renderQ(<ThemeToggle />)
    await userEvent.click(screen.getByRole("button", { name: "Switch to dark theme" }))
    await act(async () => {}) // let the MutationObserver report
    expect(document.documentElement.dataset.theme).toBe("dark")
    expect(localStorage.getItem("xss-theme")).toBe("dark")
    expect(await screen.findByRole("button", { name: "Switch to light theme" })).toBeInTheDocument()
  })
})

describe("Kit and charts", () => {
  it("renders empty, error and loading states", () => {
    renderQ(
      <>
        <EmptyState title="Nothing yet">Add something.</EmptyState>
        <ErrorState title="Broken">Try again.</ErrorState>
        <ChartSkeleton label="Loading chart" />
      </>,
    )
    expect(screen.getByText("Nothing yet")).toBeInTheDocument()
    expect(screen.getByRole("alert")).toHaveTextContent("Broken")
    expect(screen.getByLabelText("Loading chart")).toBeInTheDocument()
  })

  it("bar list prints every value", () => {
    renderQ(
      <BarList
        label="Stability"
        items={[
          { id: "EBM", value: 0.88 },
          { id: "RF-SHAP", value: 0.95, lo: 0.94, hi: 0.96 },
        ]}
        format={(v) => v.toFixed(2)}
      />,
    )
    expect(screen.getByText("0.88")).toBeInTheDocument()
    expect(screen.getByText("0.95")).toBeInTheDocument()
  })

  it("frontier renders without data errors", () => {
    const { container } = renderQ(<Frontier points={[{ cfg: "EBM", f1: 0.75, spearman: 0.88, pareto: true }]} />)
    expect(container).toBeTruthy()
  })
})
