import type { Metadata } from "next"
import Link from "next/link"
import { Suspense } from "react"

import { PageHeader } from "@/components/kit/page-header"
import { ChartSkeleton } from "@/components/kit/states"
import { buttonVariants } from "@/components/ui/button"

import { RunView } from "./run-dashboard"

export const metadata: Metadata = { title: "Run results", robots: { index: false } }

interface Props {
  params: Promise<{ id: string }>
}

async function RunFromParams({ params }: Props) {
  const { id } = await params
  return <RunView id={id} />
}

export default function RunPage({ params }: Props) {
  return (
    <>
      <PageHeader
        title="Stability dashboard"
        lede="How stable each explanation stayed in this run, what it cost in accuracy, and where explanations disagree."
        actions={
          <Link href="/runs" className={buttonVariants({ variant: "outline" })}>
            All runs
          </Link>
        }
      />
      <Suspense fallback={<ChartSkeleton height={320} label="Loading run" />}>
        <RunFromParams params={params} />
      </Suspense>
    </>
  )
}
