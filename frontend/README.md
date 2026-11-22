# XAI Stability Studio – web app

Next.js front end. See the [root README](../README.md) for what the project is and how to run everything.

```bash
npm run dev          # dev server on :3000 (copies study/results into src/data/study first)
npm test             # Vitest unit and component tests
npx playwright test  # end-to-end + axe; builds and starts its own API and app on :8100 / :3100
```

The API address is `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`); it is baked in at build time and also
sets the Content-Security-Policy `connect-src`.
