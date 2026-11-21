"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { Suspense } from "react"

import { GROUP_LABEL, NAV, type NavItem } from "./nav-items"

function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`)
}

interface NavListProps {
  onNavigate?: () => void
}

interface NavItemsProps extends NavListProps {
  pathname: string
}

/** The labelled side rail (Hallmark N3, adapted): groups by task, one cobalt tick on the active page. */
function ActiveNav({ onNavigate }: NavListProps) {
  return <NavItems pathname={usePathname()} onNavigate={onNavigate} />
}

/** Wrapped in Suspense so pages with runtime params can still prerender; the fallback is the same
 * navigation without the active marker. */
export function NavList({ onNavigate }: NavListProps) {
  return (
    <Suspense fallback={<NavItems pathname="" onNavigate={onNavigate} />}>
      <ActiveNav onNavigate={onNavigate} />
    </Suspense>
  )
}

function NavItems({ onNavigate, pathname }: NavItemsProps) {
  const groups = (["study", "studio", "help"] as const).map((g) => ({ g, items: NAV.filter((n) => n.group === g) }))
  return (
    <nav aria-label="Main" className="flex flex-col gap-6">
      {groups.map(({ g, items }) => (
        <div key={g} className="flex flex-col gap-1">
          <p className="px-3 text-xs font-medium text-faint">{GROUP_LABEL[g]}</p>
          <ul className="flex flex-col">
            {items.map((item: NavItem) => {
              const active = isActive(pathname, item.href)
              const Icon = item.icon
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={[
                      "relative flex h-9 items-center gap-3 rounded-[var(--radius-control)] px-3 text-sm whitespace-nowrap",
                      "transition-[background-color,color] duration-[var(--dur-micro)]",
                      active ? "bg-paper-3 font-medium text-ink" : "text-ink-2 hover:bg-paper-2 hover:text-ink",
                    ].join(" ")}
                  >
                    {active && <span aria-hidden className="absolute top-2 bottom-2 left-0 w-0.5 rounded-full bg-signal" />}
                    <Icon aria-hidden className={active ? "size-4 text-signal" : "size-4 text-faint"} />
                    {item.label}
                  </Link>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </nav>
  )
}
