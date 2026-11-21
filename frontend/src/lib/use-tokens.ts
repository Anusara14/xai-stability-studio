"use client"

import { useSyncExternalStore } from "react"

/** SVG presentation attributes (Recharts' stroke/fill) do not resolve CSS variables, so charts read
 * the computed token values here and re-render when the theme changes. */
function subscribe(onChange: () => void): () => void {
  const obs = new MutationObserver(onChange)
  obs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] })
  const mq = matchMedia("(prefers-color-scheme: dark)")
  mq.addEventListener("change", onChange)
  return () => {
    obs.disconnect()
    mq.removeEventListener("change", onChange)
  }
}

const snapshot = (): string => document.documentElement.dataset.theme ?? "light"

export function useTokens(): (cssVar: string) => string {
  const theme = useSyncExternalStore(subscribe, snapshot, () => "light")
  return (cssVar: string) => {
    if (typeof window === "undefined") return "currentColor"
    void theme // re-read after a theme change
    const name = cssVar.replace(/^var\((--[\w-]+)\)$/, "$1")
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "currentColor"
  }
}
