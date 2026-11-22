import AxeBuilder from "@axe-core/playwright"
import { expect, test, type Page } from "@playwright/test"

/** A small, learnable CSV: y depends on a and b, c is noise. 150 rows keeps the run to seconds. */
function csv(): string {
  const rows = ["a,b,c,y"]
  for (let i = 0; i < 150; i++) {
    const a = ((i * 37) % 100) / 10
    const b = ((i * 53) % 100) / 10
    const c = ((i * 71) % 100) / 10
    rows.push(`${a},${b},${c},${a + 0.5 * b > 7 ? "yes" : "no"}`)
  }
  return rows.join("\n")
}

/** SCREENS=1 also saves review screenshots to docs/screenshots/phase5. */
async function shot(page: Page, name: string): Promise<void> {
  if (!process.env.SCREENS) return
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: `../docs/screenshots/phase5/${name}.png`, fullPage: true })
}

async function axe(page: Page): Promise<void> {
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([])
}

test("security headers are set and the CSP blocks nothing the app needs", async ({ page }) => {
  const violations: string[] = []
  page.on("console", (m) => m.type() === "error" && /Content Security Policy/i.test(m.text()) && violations.push(m.text()))
  const res = await page.goto("/findings")
  const h = res!.headers()
  expect(h["content-security-policy"]).toContain("frame-ancestors 'none'")
  expect(h["x-content-type-options"]).toBe("nosniff")
  expect(h["x-frame-options"]).toBe("DENY")
  expect(h["x-powered-by"]).toBeUndefined()
  await page.waitForLoadState("networkidle")
  await page.getByRole("tab", { name: "Hypotheses" }).click()
  expect(violations).toEqual([])
})

test("upload → configure → run a tiny job → dashboard → PDF", async ({ page }) => {
  test.setTimeout(240_000)
  const csp: string[] = []
  page.on("console", (m) => m.type() === "error" && /Content Security Policy/i.test(m.text()) && csp.push(m.text()))
  await page.goto("/data")
  await page.locator('input[type="file"]').setInputFiles({ name: "e2e.csv", mimeType: "text/csv", buffer: Buffer.from(csv()) })
  await expect(page.getByText("Uploaded e2e.csv")).toBeVisible()
  await page.getByLabel("Target column (what the models predict)").selectOption("y")
  await expect(page.getByRole("heading", { name: "Profile: e2e.csv" })).toBeVisible()
  await axe(page)
  await page.getByRole("link", { name: "Next: degrade the data" }).click()

  await expect(page.getByRole("table")).toBeVisible()
  await axe(page)
  await shot(page, "lab-preview")
  await page.getByRole("button", { name: "20% missing" }).click()
  await page.getByRole("link", { name: "Next: choose models" }).click()

  // the checkboxes are visually hidden inside their cards, so press the card
  for (const name of ["Explainable Boosting Machine", "Decision tree (depth ≤ 4)", "Random forest", "XGBoost"]) {
    await page.getByText(name, { exact: true }).click()
    await expect(page.getByRole("checkbox", { name: new RegExp(name.split(" ")[0]) })).not.toBeChecked()
  }
  for (const name of ["Repeats", "Test rows explained"]) {
    await page.getByRole("slider", { name }).focus()
    await page.keyboard.press("Home")
  }
  await expect(page.getByRole("slider", { name: "Repeats" })).toHaveValue("1")
  await axe(page)
  await page.getByRole("link", { name: "Next: review and run" }).click()

  await expect(page.getByText(/training runs, about/)).toBeVisible()
  await axe(page)
  await page.getByRole("button", { name: "Start run" }).click()
  await page.waitForURL(/\/runs\/[\w-]+$/)
  const pdf = page.getByRole("link", { name: "Download PDF report" })
  await expect(pdf).toBeVisible({ timeout: 180_000 })
  await axe(page)
  await expect(page.getByText(/nan/i)).toHaveCount(0) // one-model runs have undefined ratios
  await shot(page, "dashboard-light")

  const res = await page.request.get((await pdf.getAttribute("href"))!)
  expect(res.ok()).toBe(true)
  expect(res.headers()["content-type"]).toContain("application/pdf")
  expect((await res.body()).subarray(0, 5).toString()).toBe("%PDF-")

  await page.goto("/export")
  await expect(page.getByRole("link", { name: /PDF report for this run/ }).first()).toBeVisible()
  await axe(page)
  expect(csp).toEqual([]) // fetch, SSE and downloads all allowed by connect-src
})

for (const scheme of ["light", "dark"] as const) {
  for (const path of ["/", "/findings", "/methods", "/runs", "/export", "/design", "/data", "/lab", "/models", "/run"]) {
    test(`axe (${scheme}): ${path}`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: scheme })
      await page.goto(path)
      await page.waitForLoadState("networkidle")
      await axe(page)
      await shot(page, `${path === "/" ? "overview" : path.slice(1)}-${scheme}`)
      // the findings page hides most of its content behind tabs: check every panel
      for (const tab of await page.getByRole("tab").all()) {
        await tab.click()
        await axe(page)
      }
    })
  }
}
