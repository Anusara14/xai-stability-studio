import Link from "next/link"

/** The mark: a ruler tick over a steady baseline — "measured stability". Text carries the name. */
export function Wordmark() {
  return (
    <Link href="/" className="group inline-flex items-center gap-2.5 rounded-[var(--radius-control)] text-ink">
      <svg aria-hidden viewBox="0 0 20 20" className="size-5 text-signal">
        <path d="M2 15.5h16" stroke="currentColor" strokeWidth="1.6" fill="none" strokeLinecap="round" />
        <path d="M5 15.5V11M10 15.5V4.5M15 15.5V11" stroke="currentColor" strokeWidth="1.6" fill="none" strokeLinecap="round" />
      </svg>
      <span className="font-display text-[0.95rem] font-semibold tracking-[-0.01em]">XAI Stability Studio</span>
    </Link>
  )
}
