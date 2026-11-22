import { fileURLToPath } from "node:url"

import { defineConfig } from "vitest/config"

export default defineConfig({
  oxc: { jsx: { runtime: "automatic" } },
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/unit/**/*.test.{ts,tsx}"],
    coverage: {
      provider: "v8",
      include: ["src/lib/**", "src/components/**", "src/app/**"],
      exclude: ["src/components/ui/**", "src/**/*.d.ts", "src/app/layout.tsx"],
      reporter: ["text-summary", "text"],
      thresholds: { lines: 80, statements: 80, functions: 70, branches: 70 }, // CI fails below these
    },
  },
})
