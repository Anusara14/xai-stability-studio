import type { NextConfig } from "next"

const API = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "")
// NEXT_PUBLIC_API_URL="" means same-origin: the browser calls /api/* on this site and Next forwards it to the
// API server below. One address then serves everything, e.g. behind a single Cloudflare Tunnel.
const SAME_ORIGIN = API === ""
const API_TARGET = (process.env.API_PROXY_TARGET ?? "http://localhost:8000").replace(/\/$/, "")
const dev = process.env.NODE_ENV !== "production"

// ponytail: script-src keeps 'unsafe-inline' because Next streams its RSC payload in inline <script>s
// without a nonce on static and partially prerendered pages. A per-request nonce (proxy.ts) would
// remove it but turn every page dynamic. Risk is low: React escapes all output, there is no
// dangerouslySetInnerHTML except the fixed theme script, and no user HTML is ever rendered.
const CSP = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'", // inline style attributes (chart colours, bar widths)
  "img-src 'self' data: blob:",
  "font-src 'self'", // next/font self-hosts the fonts
  `connect-src 'self' ${API}${dev ? " ws:" : ""}`, // fetch + SSE to the Studio API
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ")

const nextConfig: NextConfig = {
  // e2e builds to its own folder so its API URL never leaks into the normal build
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  poweredByHeader: false,
  // gzip would buffer the live-progress stream that Next forwards in same-origin mode; a tunnel or proxy in
  // front compresses instead.
  compress: !SAME_ORIGIN,
  cacheComponents: true,
  partialPrefetching: true,
  async rewrites() {
    return SAME_ORIGIN ? [{ source: "/api/:path*", destination: `${API_TARGET}/api/:path*` }] : []
  },
  // HSTS is left to the TLS-terminating proxy of a real deployment; this app is served over http locally.
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Content-Security-Policy", value: CSP },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), browsing-topics=()" },
        ],
      },
    ]
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
}

export default nextConfig
