interface WireProps {
  label: string
  note?: string
  className?: string
}

/** Wireframe placeholder (Phase 4 only): an honest, labelled block — never fake content. */
export function Wire({ label, note, className = "h-40" }: WireProps) {
  return (
    <div className={`flex flex-col justify-between rounded-[var(--radius-panel)] border border-dashed border-rule-2 bg-paper-2 p-4 ${className}`}>
      <span className="text-sm font-medium text-ink">{label}</span>
      {note && <span className="text-xs text-faint">{note}</span>}
    </div>
  )
}

export function WireNote() {
  return (
    <p className="mb-8 w-fit rounded-[var(--radius-control)] border border-rule bg-paper-2 px-3 py-2 text-xs text-ink-2">
      Wireframe for design review. Built and wired to the API in Phase 5.
    </p>
  )
}
