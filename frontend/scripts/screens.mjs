// Design-review screenshots (Phase 4). Usage: node scripts/screens.mjs [baseUrl] [outDir]
import { mkdirSync } from "node:fs"
import { chromium } from "@playwright/test"

const base = process.argv[2] ?? "http://localhost:3000"
const out = process.argv[3] ?? "../docs/screenshots/phase4"
mkdirSync(out, { recursive: true })

const shots = [
  ["overview", "/", "desktop", "light", true],
  ["overview", "/", "desktop", "dark", true],
  ["overview", "/", "mobile", "light", false],
  ["overview", "/", "tablet", "dark", false],
  ["design-system", "/design", "desktop", "light", true],
  ["design-system", "/design", "desktop", "dark", false],
  ["findings-wireframe", "/findings", "desktop", "light", false],
  ["lab-wireframe", "/lab", "desktop", "dark", false],
  ["dashboard-wireframe", "/runs", "desktop", "light", false],
  ["data-wireframe", "/data", "mobile", "dark", false],
]
const sizes = { desktop: { width: 1440, height: 900 }, tablet: { width: 768, height: 1024 }, mobile: { width: 375, height: 812 } }

const browser = await chromium.launch()
for (const [name, path, size, theme, full] of shots) {
  const ctx = await browser.newContext({ viewport: sizes[size], colorScheme: theme, deviceScaleFactor: size === "mobile" ? 2 : 1 })
  await ctx.addInitScript((t) => localStorage.setItem("xss-theme", t), theme)
  const page = await ctx.newPage()
  await page.goto(base + path, { waitUntil: "networkidle" })
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: `${out}/${name}-${size}-${theme}.png`, fullPage: full })
  await ctx.close()
}
await browser.close()
console.log(`saved ${shots.length} screenshots to ${out}`)
