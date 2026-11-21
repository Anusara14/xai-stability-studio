import type { ReactNode } from "react"

interface PageHeaderProps {
  title: string
  lede?: ReactNode
  actions?: ReactNode
}

/** Title left, lede and actions beside it on wide screens (modern-minimal two-column head). */
export function PageHeader({ title, lede, actions }: PageHeaderProps) {
  return (
    <header className="mb-10 grid gap-4 border-b border-rule pb-8 md:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] md:items-end md:gap-12">
      <h1 className="text-[length:var(--text-2xl)] font-semibold">{title}</h1>
      <div className="flex flex-col gap-4">
        {lede && <p className="max-w-[62ch] text-ink-2">{lede}</p>}
        {actions && <div className="flex flex-wrap gap-3">{actions}</div>}
      </div>
    </header>
  )
}
