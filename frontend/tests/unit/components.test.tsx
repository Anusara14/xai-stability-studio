import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ChartFrame } from "@/components/charts/chart-frame"
import { Heatmap } from "@/components/charts/heatmap"
import { ImportanceCompare } from "@/components/charts/importance-compare"
import { SeriesLegend } from "@/components/charts/legend"
import { Verdict } from "@/components/kit/verdict"

describe("Verdict", () => {
  it("states the verdict in words, not colour alone", () => {
    render(<Verdict value="partly supported" />)
    expect(screen.getByText("Partly supported")).toBeInTheDocument()
  })
})

describe("ChartFrame", () => {
  it("switches between the chart and its table", async () => {
    render(<ChartFrame title="T" summary="S" howToRead="H" chart={<p>the chart</p>} table={<p>the table</p>} />)
    expect(screen.getByRole("figure", { name: "T" })).toHaveAccessibleDescription("S")
    expect(screen.getByText("the chart")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Table" }))
    expect(screen.getByText("the table")).toBeInTheDocument()
    expect(screen.queryByText("the chart")).not.toBeInTheDocument()
  })
})

describe("SeriesLegend", () => {
  it("reports pressed state and toggles by id", async () => {
    const onToggle = vi.fn()
    render(<SeriesLegend ids={["EBM", "RF-LIME"]} hidden={new Set(["RF-LIME"])} onToggle={onToggle} />)
    expect(screen.getByRole("button", { name: "EBM" })).toHaveAttribute("aria-pressed", "true")
    expect(screen.getByRole("button", { name: "RF-LIME" })).toHaveAttribute("aria-pressed", "false")
    await userEvent.click(screen.getByRole("button", { name: "RF-LIME" }))
    expect(onToggle).toHaveBeenCalledWith("RF-LIME")
  })
})

describe("Heatmap", () => {
  it("prints every value and a dash for missing cells", () => {
    render(
      <Heatmap
        caption="c"
        rows={["A", "B"]}
        cols={["x", "y"]}
        values={[
          [0.5, null],
          [0.25, 1],
        ]}
      />,
    )
    const rowB = screen.getByRole("row", { name: /B/ })
    expect(within(rowB).getByText("0.25")).toBeInTheDocument()
    expect(within(rowB).getByText("1.00")).toBeInTheDocument()
    expect(within(screen.getByRole("row", { name: /A/ })).getByText("–")).toBeInTheDocument()
  })
})

describe("ImportanceCompare", () => {
  it("ranks features by share and shows both ranks", () => {
    render(
      <ImportanceCompare
        features={["a", "b", "c"]}
        baseline={[0.6, 0.3, 0.1]}
        degraded={[0.2, 0.7, 0.1]}
        degradedLabel="20% missing"
        top={2}
      />,
    )
    const rows = screen.getAllByRole("row").slice(1) // skip header
    expect(rows).toHaveLength(2)
    expect(within(rows[0]).getByRole("rowheader")).toHaveTextContent("b")
    expect(within(rows[0]).getByText("30.0%, #2")).toBeInTheDocument()
    expect(within(rows[0]).getByText("70.0%, #1")).toBeInTheDocument()
  })
})
