# Security review (Phase 7, 22 November 2026)

XAI Stability Studio is a local research tool with no user accounts. Anyone who can reach the API can use it, so the controls below
limit abuse and protect the machine it runs on rather than separating users.

## Dependency audit

| Tool | Scope | Result |
| --- | --- | --- |
| `pip-audit` | all 93 locked Python packages (`uv export`) | No known vulnerabilities |
| `npm audit --omit=dev` | frontend runtime dependencies | 0 vulnerabilities |
| `npm audit` | including dev tooling | 4 moderate, all `minimatch` (ReDoS via glob patterns) under the `shadcn` CLI |

`shadcn` was moved to `devDependencies`: the app only imports its `tailwind.css` at build time, and the vulnerable glob code runs only
when a developer invokes the CLI with their own patterns. No fix exists yet without downgrading the CLI.

## Checks against the secure-coding checklist

| Area | Status |
| --- | --- |
| Object references (IDOR) | Dataset and run ids are 128-bit random (`secrets.token_hex(16)`) and validated against a strict pattern on every route. Unknown ids return 404. |
| Path traversal | Files are found by validated id only; uploads are stored as `<id>.csv`, never under the client's file name. |
| SQL injection | SQLAlchemy Core with bound parameters throughout; no string-built SQL. |
| File upload | CSV only; size capped by `Content-Length` before the body is read (5 MB), plus row, column and header checks; duplicate headers rejected. |
| XSS | React escapes all output. The only `dangerouslySetInnerHTML` is a fixed theme script with no input. PDF text is XML-escaped before ReportLab sees it, so column names cannot inject ReportLab markup. |
| CSV formula injection | Exported tables contain configuration and scenario names only, never uploaded column names. |
| CSRF | No cookies or sessions, so no ambient credentials to ride on; CORS allows only the configured frontend origin. |
| Errors | Internal errors return a generic message; stack traces stay in the server log. |
| Abuse limits | Per-IP rate limit, queue cap, SSE connection cap and lifetime, run-size caps, 7-day retention sweep of uploads and runs. |
| Secrets | None in the code; configuration comes from environment variables (`.env.example`). The only `NEXT_PUBLIC_` value is the API URL. |

## Headers

API: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`,
`Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` (except the OpenAPI docs pages).

Frontend (`next.config.ts`): `Content-Security-Policy` with `default-src 'self'`, `connect-src` limited to the API origin,
`object-src 'none'`, `base-uri 'self'`, `form-action 'self'`, `frame-ancestors 'none'`; plus `nosniff`, `X-Frame-Options: DENY`,
`Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and no `X-Powered-By`. The e2e suite asserts these headers
and fails on any CSP violation during the full upload-to-PDF flow.

## Known limits

- **`script-src 'unsafe-inline'`.** Next.js streams its page data in inline scripts without a nonce on static and partially
  prerendered pages. A per-request nonce would remove this but make every page dynamic. With no user HTML rendered anywhere, the
  remaining XSS risk is low.
- **No HSTS.** The app is served over plain HTTP locally; a public deployment should add HSTS at its TLS proxy.
- **Shared rate-limit bucket behind a proxy.** `X-Forwarded-For` is not trusted, so behind a reverse proxy all clients share one bucket.
- **Run history is public to API callers.** Set `XSS_EXPOSE_HISTORY=0` before exposing the API beyond your machine.
