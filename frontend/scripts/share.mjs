// Same-origin build for sharing one public link (e.g. a Cloudflare Tunnel): the browser calls /api/* on this
// site and Next forwards it to the API (API_PROXY_TARGET, default http://localhost:8000).
// Usage: node scripts/share.mjs build | start [port]
import { spawnSync } from "node:child_process"

const [cmd = "start", port = "3000"] = process.argv.slice(2)
const env = { ...process.env, NEXT_PUBLIC_API_URL: "", NEXT_DIST_DIR: ".next-share", NEXT_TELEMETRY_DISABLED: "1" }
const args = cmd === "build" ? ["build"] : ["start", "-p", port]
const r = spawnSync("npx", ["next", ...args], { env, stdio: "inherit", shell: process.platform === "win32" })
process.exit(r.status ?? 1)
