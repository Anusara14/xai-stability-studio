// Copies the engine's study outputs into the app as static JSON (master prompt §6: Findings from static JSON).
// The UI never types a number by hand: everything it shows comes from these files.
import { copyFileSync, existsSync, mkdirSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const here = dirname(fileURLToPath(import.meta.url))
const src = join(here, "..", "..", "study", "results")
const out = join(here, "..", "src", "data", "study")
const files = [
  ["summary.json", "summary.json"],
  ["ui/findings.json", "findings.json"],
  ["ui/explanations.json", "explanations.json"],
]

mkdirSync(out, { recursive: true })
for (const [from, to] of files) {
  const p = join(src, from)
  if (!existsSync(p)) {
    console.error(`missing ${p} — run \`make study\` first`)
    process.exit(1)
  }
  copyFileSync(p, join(out, to))
}
console.log(`synced ${files.length} study files`)
