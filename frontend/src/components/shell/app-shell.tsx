import type { ReactNode } from "react"

import { MobileNav } from "./mobile-nav"
import { NavList } from "./nav-rail"
import { ThemeToggle } from "./theme-toggle"
import { Wordmark } from "./wordmark"

interface AppShellProps {
  children: ReactNode
}

/** Rail + content. The rail is the only chrome; pages own their own headings. */
export function AppShell({ children }: AppShellProps) {
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[var(--rail-width)_minmax(0,1fr)]">
      <a
        href="#main"
        className="sr-only z-[var(--z-toast)] rounded-[var(--radius-control)] bg-signal px-3 py-2 text-signal-ink focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>

      <header className="sticky top-0 z-[var(--z-sticky)] flex h-14 items-center justify-between border-b border-rule bg-paper/90 px-4 backdrop-blur-sm lg:hidden">
        <Wordmark />
        <div className="flex items-center gap-1">
          <ThemeToggle />
          <MobileNav />
        </div>
      </header>

      <aside className="sticky top-0 hidden h-dvh flex-col gap-8 border-r border-rule bg-paper px-4 py-6 lg:flex">
        <div className="px-1">
          <Wordmark />
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">
          <NavList />
        </div>
        <div className="flex items-center justify-between px-1">
          <span className="text-xs text-faint">AID0404 capstone</span>
          <ThemeToggle />
        </div>
      </aside>

      <div className="flex min-w-0 flex-col">
        <main
          id="main"
          tabIndex={-1}
          className="mx-auto w-full max-w-[var(--content-max)] flex-1 px-4 py-8 outline-none sm:px-8 lg:px-12 lg:py-12"
        >
          {children}
        </main>
        <footer className="mx-auto w-full max-w-[var(--content-max)] px-4 pb-8 sm:px-8 lg:px-12">
          <p className="max-w-[75ch] border-t border-rule pt-4 text-xs leading-relaxed text-faint">
            Built for the AID0404 capstone at Distance Learning Centre, Colombo, 2026. Data from the UCI Machine Learning Repository under
            CC BY 4.0. A research prototype, not for clinical decisions. Code under the MIT licence, written with AI assistance and checked
            by the team.
          </p>
        </footer>
      </div>
    </div>
  )
}
