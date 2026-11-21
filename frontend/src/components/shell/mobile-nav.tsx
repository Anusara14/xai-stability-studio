"use client"

import { Menu } from "lucide-react"
import { useState } from "react"

import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet"

import { NavList } from "./nav-rail"

/** Below the rail breakpoint the same navigation opens in a sheet. */
export function MobileNav() {
  const [open, setOpen] = useState(false)
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        aria-label="Open navigation"
        className="inline-flex size-10 items-center justify-center rounded-[var(--radius-control)] text-ink hover:bg-paper-3"
      >
        <Menu aria-hidden className="size-5" />
      </SheetTrigger>
      <SheetContent side="left" className="w-[min(20rem,85vw)] bg-paper p-5">
        <SheetTitle className="font-display text-base text-ink">XAI Stability Studio</SheetTitle>
        <NavList onNavigate={() => setOpen(false)} />
      </SheetContent>
    </Sheet>
  )
}
