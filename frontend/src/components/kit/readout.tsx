interface ReadoutProps {
  label: string
  value: string
  hint?: string
}

/** A statistic as an instrument readout: the value in Plex Mono (the page's outlier face), the label in plain words. */
export function Readout({ label, value, hint }: ReadoutProps) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-xs text-faint">{label}</dt>
      <dd className="tnum font-mono text-sm text-ink" title={hint}>
        {value}
      </dd>
    </div>
  )
}
