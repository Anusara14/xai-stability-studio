"use client"

import { Moon, Sun } from "lucide-react"
import { useSyncExternalStore } from "react"

type Theme = "light" | "dark"

function read(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light"
}

function subscribe(onChange: () => void): () => void {
  const obs = new MutationObserver(onChange)
  obs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] })
  return () => obs.disconnect()
}

/** Light/dark switch. The initial theme is set before paint by the inline script in layout.tsx. */
export function ThemeToggle() {
  const theme = useSyncExternalStore<Theme | null>(subscribe, read, () => null)

  function toggle(): void {
    const next: Theme = read() === "dark" ? "light" : "dark"
    document.documentElement.dataset.theme = next
    try {
      localStorage.setItem("xss-theme", next)
    } catch {
      /* private mode: the choice lasts for this page only */
    }
  }

  const label = theme === "dark" ? "Switch to light theme" : "Switch to dark theme"
  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={label}
      title={label}
      className="inline-flex size-9 items-center justify-center rounded-[var(--radius-control)] text-ink-2 transition-[background-color,color] duration-[var(--dur-micro)] hover:bg-paper-3 hover:text-ink"
    >
      {theme === "dark" ? <Sun aria-hidden className="size-4" /> : <Moon aria-hidden className="size-4" />}
    </button>
  )
}
