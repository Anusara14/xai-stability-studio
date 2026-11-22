"use client"

import { Check } from "lucide-react"
import Link from "next/link"

import { buttonVariants } from "@/components/ui/button"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import type { ModelId } from "@/lib/api"
import { setDraft, useDraft } from "@/lib/draft"

interface ModelInfo {
  id: ModelId
  name: string
  explains: string
  how: string
  cost: string
}

const BUILT_IN: ModelInfo[] = [
  {
    id: "EBM",
    name: "Explainable Boosting Machine",
    explains: "Term importance (built in)",
    how: "An additive model of one learned curve per feature. Its explanation is the model itself: how much each curve moves the prediction.",
    cost: "Slowest to train, instant to explain",
  },
  {
    id: "LR",
    name: "Logistic regression",
    explains: "Standardised coefficients (built in)",
    how: "One weight per feature on standardised data. The size of a weight is its importance; weight × value explains one row.",
    cost: "Fast",
  },
  {
    id: "DT",
    name: "Decision tree (depth ≤ 4)",
    explains: "Impurity importance (built in)",
    how: "A short series of yes/no splits. Importance is how much each feature's splits purify the classes. Global only.",
    cost: "Fast",
  },
]

const BLACK_BOX: ModelInfo[] = [
  {
    id: "RF",
    name: "Random forest",
    explains: "TreeSHAP and LIME (after the fact)",
    how: "Hundreds of trees voting. TreeSHAP computes exact Shapley values for trees; LIME fits a small linear model around each row.",
    cost: "Moderate; LIME is the slowest step",
  },
  {
    id: "XGB",
    name: "XGBoost",
    explains: "TreeSHAP and LIME (after the fact)",
    how: "Gradient-boosted trees, each correcting the last. Explained with the same two tools as the forest.",
    cost: "Fast to train; LIME adds time",
  },
]

function ModelCard({ m, on }: { m: ModelInfo; on: boolean }) {
  return (
    <label
      className={`relative flex cursor-pointer flex-col gap-2 rounded-[var(--radius-panel)] border p-5 transition-[border-color,background-color] duration-[var(--dur-micro)] has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[var(--color-focus)] ${
        on ? "border-signal bg-signal-soft" : "border-rule hover:border-rule-2"
      }`}
    >
      <input
        type="checkbox"
        checked={on}
        onChange={() => setDraft((d) => ({ models: on ? d.models.filter((x) => x !== m.id) : [...d.models, m.id] }))}
        className="sr-only"
      />
      <span
        aria-hidden
        className={`absolute top-4 right-4 inline-flex size-5 items-center justify-center rounded-[4px] border ${on ? "border-signal bg-signal text-signal-ink" : "border-control"}`}
      >
        {on && <Check className="size-3.5" />}
      </span>
      <span className="pr-8 font-display font-semibold text-ink">{m.name}</span>
      <span className="text-sm font-medium text-signal">{m.explains}</span>
      <span className="text-sm text-ink-2">{m.how}</span>
      <span className="mt-auto pt-2 text-xs text-faint">{m.cost}</span>
    </label>
  )
}

function Setting({
  id,
  label,
  hint,
  value,
  min,
  max,
  step,
  onChange,
  unit = "",
}: {
  id: string
  label: string
  hint: string
  value: number
  min: number
  max: number
  step: number
  onChange: (v: number) => void
  unit?: string
}) {
  return (
    <div className="flex flex-col gap-3">
      <div className="flex justify-between text-sm text-ink">
        <span id={id}>{label}</span>
        <span className="font-mono">
          {value}
          {unit}
        </span>
      </div>
      <Slider
        aria-labelledby={id}
        value={[value]}
        onValueChange={(v) => onChange(Number(Array.isArray(v) ? v[0] : v))}
        min={min}
        max={max}
        step={step}
      />
      <p className="text-xs text-faint">{hint}</p>
    </div>
  )
}

export function ModelPicker() {
  const d = useDraft()
  const has = (id: ModelId) => d.models.includes(id)
  return (
    <div className="flex flex-col gap-12">
      <fieldset className="flex flex-col gap-4">
        <legend className="mb-1 text-[length:var(--text-md)] font-semibold text-ink">Models that explain themselves</legend>
        <div className="grid gap-3 md:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)_minmax(0,1fr)]">
          {BUILT_IN.map((m) => (
            <ModelCard key={m.id} m={m} on={has(m.id)} />
          ))}
        </div>
      </fieldset>
      <fieldset className="flex flex-col gap-4">
        <legend className="mb-1 text-[length:var(--text-md)] font-semibold text-ink">Black boxes explained after the fact</legend>
        <div className="grid gap-3 md:grid-cols-2">
          {BLACK_BOX.map((m) => (
            <ModelCard key={m.id} m={m} on={has(m.id)} />
          ))}
        </div>
      </fieldset>

      <section aria-labelledby="settings-h" className="flex flex-col gap-6 border-t border-rule pt-8">
        <h2 id="settings-h" className="text-[length:var(--text-md)] font-semibold">
          Run settings
        </h2>
        <div className="grid max-w-4xl gap-8 md:grid-cols-3">
          <Setting
            id="rep"
            label="Repeats"
            hint="Each repeat uses a different train/test split. More repeats, steadier results."
            value={d.repeats}
            min={1}
            max={5}
            step={1}
            onChange={(v) => setDraft({ repeats: v })}
          />
          <Setting
            id="loc"
            label="Test rows explained"
            hint="Fixed rows used for local stability and decoupling."
            value={d.n_local}
            min={5}
            max={30}
            step={5}
            onChange={(v) => setDraft({ n_local: v })}
          />
          <Setting
            id="lime"
            label="LIME samples per row"
            hint="More samples make LIME steadier but slower."
            value={d.lime_samples}
            min={100}
            max={500}
            step={100}
            onChange={(v) => setDraft({ lime_samples: v })}
          />
        </div>
        <label className="flex max-w-xl items-center justify-between gap-4 text-sm text-ink">
          Tune hyperparameters on the clean data first (slower)
          <Switch checked={d.tune} onCheckedChange={(v) => setDraft({ tune: v })} />
        </label>
      </section>

      <div className="flex flex-wrap items-center gap-4 border-t border-rule pt-6">
        {d.models.length ? (
          <Link href="/run" className={buttonVariants()}>
            Next: review and run
          </Link>
        ) : (
          <p className="text-sm text-bad">Choose at least one model.</p>
        )}
      </div>
    </div>
  )
}
