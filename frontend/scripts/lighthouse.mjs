// Lighthouse on every page (mobile, simulated throttling). Fails if any category is under 90.
// Usage: node scripts/lighthouse.mjs [baseUrl] [out.json] — needs `next start` (and the API for live pages).
import { launch } from "chrome-launcher"
import { writeFileSync } from "node:fs"
import lighthouse from "lighthouse"

const base = process.argv[2] ?? "http://localhost:3000"
const pages = ["/", "/findings", "/data", "/lab", "/models", "/run", "/runs", "/export", "/methods"]
const MIN = 90
const lhVersion = JSON.parse(
  (await import("node:fs")).readFileSync(new URL("../node_modules/lighthouse/package.json", import.meta.url)),
).version

const chrome = await launch({ chromeFlags: ["--headless=new"] })
let failed = false
const results = []
for (const p of pages) {
  const { lhr } = await lighthouse(base + p, { port: chrome.port, output: "json", logLevel: "error" })
  const s = Object.fromEntries(Object.values(lhr.categories).map((c) => [c.id, Math.round(c.score * 100)]))
  const a = lhr.audits
  results.push({
    page: p,
    scores: s,
    lcp_ms: a["largest-contentful-paint"].numericValue,
    tbt_ms: a["total-blocking-time"].numericValue,
    cls: a["cumulative-layout-shift"].numericValue,
  })
  const bad = Object.values(s).some((v) => v < MIN)
  failed ||= bad
  console.log(
    `${bad ? "FAIL" : "ok  "} ${p.padEnd(10)} perf ${s.performance} a11y ${s.accessibility} bp ${s["best-practices"]} seo ${s.seo}` +
      `  LCP ${a["largest-contentful-paint"].displayValue} TBT ${a["total-blocking-time"].displayValue} CLS ${a["cumulative-layout-shift"].displayValue}`,
  )
  if (bad)
    for (const c of Object.values(lhr.categories))
      for (const r of c.auditRefs)
        if (r.weight > 0 && a[r.id].score !== null && a[r.id].score < 0.9)
          console.log(`       ${c.id}: ${r.id} (${a[r.id].displayValue ?? a[r.id].score})`)
}
chrome.kill()
if (process.argv[3]) writeFileSync(process.argv[3], JSON.stringify({ lighthouse: lhVersion, formFactor: "mobile", results }, null, 1))
process.exit(failed ? 1 : 0)
