"use client"

import { useEffect, useState } from "react"

import { api, Progress, TERMINAL, type Progress as ProgressT } from "./api"

/** Live progress over Server-Sent Events. EventSource reconnects on its own; once a terminal state
 * arrives the stream is closed. `initial` comes from the status endpoint so the UI never starts blank. */
export function useJobEvents(id: string, initial: ProgressT | null): ProgressT | null {
  const [state, setState] = useState<ProgressT | null>(initial)
  const terminal = !!initial && TERMINAL.includes(initial.status)
  useEffect(() => {
    if (terminal) return
    const es = new EventSource(api.eventsUrl(id))
    es.addEventListener("progress", (e) => {
      const parsed = Progress.safeParse(JSON.parse((e as MessageEvent<string>).data))
      if (!parsed.success) return
      setState(parsed.data)
      if (TERMINAL.includes(parsed.data.status)) es.close()
    })
    return () => es.close()
  }, [id, terminal])
  return state ?? initial
}
