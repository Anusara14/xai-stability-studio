"use client"

import { Check } from "lucide-react"
import Link from "next/link"

import { useDraft } from "@/lib/draft"

const STEPS = [
  { href: "/data", label: "Dataset" },
  { href: "/lab", label: "Degradation" },
  { href: "/models", label: "Models" },
  { href: "/run", label: "Run" },
] as const

interface StudioStepsProps {
  current: (typeof STEPS)[number]["href"]
}

/** The four steps of a custom run; done steps show a check, the current one the signal tick. */
export function StudioSteps({ current }: StudioStepsProps) {
  const d = useDraft()
  const done: Record<string, boolean> = {
    "/data": !!d.dataset && (d.dataset.kind === "benchmark" || !!d.target?.column),
    "/lab": d.scenarios.length > 0,
    "/models": d.models.length > 0,
    "/run": false,
  }
  return (
    <nav aria-label="Steps of a custom run" className="mb-8">
      <ol className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
        {STEPS.map((s, i) => {
          const isCurrent = s.href === current
          return (
            <li key={s.href}>
              <Link
                href={s.href}
                aria-current={isCurrent ? "step" : undefined}
                className={`inline-flex items-center gap-2 rounded-[var(--radius-control)] whitespace-nowrap ${isCurrent ? "font-medium text-ink" : "text-ink-2 hover:text-ink"}`}
              >
                <span
                  aria-hidden
                  className={`inline-flex size-6 items-center justify-center rounded-full border text-xs ${
                    done[s.href]
                      ? "border-good bg-good-soft text-good"
                      : isCurrent
                        ? "border-signal text-signal"
                        : "border-rule-2 text-faint"
                  }`}
                >
                  {done[s.href] ? <Check className="size-3.5" /> : i + 1}
                </span>
                {s.label}
                {done[s.href] && <span className="sr-only">(done)</span>}
              </Link>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
