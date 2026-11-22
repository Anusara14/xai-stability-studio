import type { Metadata } from "next"

import { DASH } from "@/components/charts/legend"
import { PageHeader } from "@/components/kit/page-header"
import { Readout } from "@/components/kit/readout"
import { ChartSkeleton, EmptyState, ErrorState } from "@/components/kit/states"
import { Verdict } from "@/components/kit/verdict"
import { Button } from "@/components/ui/button"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import { CONFIG_ORDER, seriesVar } from "@/lib/study"

export const metadata: Metadata = { title: "Design system", robots: { index: false } }

const SWATCHES: [string, string][] = [
  ["paper", "--color-paper"],
  ["paper-2", "--color-paper-2"],
  ["paper-3", "--color-paper-3"],
  ["rule", "--color-rule"],
  ["rule-2", "--color-rule-2"],
  ["faint", "--color-faint"],
  ["ink-2", "--color-ink-2"],
  ["ink", "--color-ink"],
  ["signal", "--color-signal"],
  ["graphite", "--color-graphite"],
  ["good", "--color-good"],
  ["warn", "--color-warn"],
  ["bad", "--color-bad"],
]

const TYPE: [string, string, string][] = [
  ["Figure · Space Grotesk 600, tabular", "var(--text-figure)", "font-display font-semibold tnum tracking-[-0.045em]"],
  ["Display · Space Grotesk 600", "var(--text-display)", "font-display"],
  ["Heading · Space Grotesk 600", "var(--text-xl)", "font-display"],
  ["Body · IBM Plex Sans 400", "var(--text-base)", "font-sans"],
  ["Readout · Plex Mono 400", "var(--text-sm)", "font-mono"],
]

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-5 border-t border-rule pt-8 first-of-type:border-t-0 first-of-type:pt-0">
      <h2 className="text-[length:var(--text-lg)] font-semibold">{title}</h2>
      {children}
    </section>
  )
}

export default function DesignPage() {
  return (
    <div className="flex flex-col gap-12">
      <PageHeader
        title="Design system"
        lede="Cobalt, adapted for a research instrument: cool engineered paper, one cobalt signal, hairlines instead of shadows, and charts as the only imagery."
      />

      <Section title="Colour tokens">
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
          {SWATCHES.map(([name, v]) => (
            <li key={name} className="flex flex-col gap-2">
              <span className="h-14 rounded-[var(--radius-control)] border border-rule" style={{ background: `var(${v})` }} />
              <span className="text-sm text-ink">{name}</span>
              <code className="font-mono text-xs text-faint">{v}</code>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Type">
        <ul className="flex flex-col gap-5">
          {TYPE.map(([label, size, family]) => (
            <li key={label} className="grid gap-1 md:grid-cols-[14rem_minmax(0,1fr)] md:items-baseline">
              <span className="text-sm text-faint">{label}</span>
              <span className={`${family} leading-tight text-ink`} style={{ fontSize: size }}>
                {size === "var(--text-figure)" ? "22.2×" : "Explanations moved, predictions held"}
              </span>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Buttons, all eight states">
        <div className="flex flex-wrap items-center gap-3">
          <Button>Default</Button>
          <Button className="bg-[color-mix(in_oklch,var(--color-signal),var(--color-ink)_14%)]">Hover</Button>
          <Button className="outline-2 outline-offset-2 outline-[var(--color-focus)]">Focus</Button>
          <Button className="translate-y-px">Active</Button>
          <Button disabled>Disabled</Button>
          <Button loading>Running</Button>
          <Button variant="outline" aria-invalid>
            Fix the target
          </Button>
          <Button variant="outline" data-state="done">
            Saved
          </Button>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="outline">Outline</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="destructive">Cancel run</Button>
          <Button variant="link">Text link</Button>
        </div>
      </Section>

      <Section title="Controls">
        <div className="grid max-w-xl gap-6">
          <label className="flex flex-col gap-3">
            <span className="flex justify-between text-sm text-ink">
              Missing values in training data <span className="font-mono text-ink-2">20%</span>
            </span>
            <Slider defaultValue={[20]} max={50} step={5} aria-label="Missing values in training data" />
          </label>
          <label className="flex items-center justify-between gap-4 text-sm text-ink">
            Use KNN imputation instead of the median
            <Switch aria-label="Use KNN imputation" />
          </label>
        </div>
      </Section>

      <Section title="Verdicts and readouts">
        <div className="flex flex-wrap gap-3">
          <Verdict value="supported" />
          <Verdict value="partly supported" />
          <Verdict value="not supported" />
          <Verdict value="not evaluable" />
        </div>
        <dl className="flex flex-wrap gap-10">
          <Readout label="Friedman χ²" value="147.2" />
          <Readout label="p" value="< 0.001" />
          <Readout label="Blocks" value="33" />
          <Readout label="Effect size r" value="0.82" />
        </dl>
      </Section>

      <Section title="Chart palette (fixed order, colour + line style)">
        <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {CONFIG_ORDER.map((c) => (
            <li key={c} className="flex items-center gap-3 text-sm text-ink">
              <svg aria-hidden width="40" height="10" viewBox="0 0 40 10">
                <line
                  x1="2"
                  y1="5"
                  x2="38"
                  y2="5"
                  style={{ stroke: seriesVar(c) }}
                  strokeWidth="3"
                  strokeDasharray={DASH[c]}
                  strokeLinecap="round"
                />
              </svg>
              {c}
            </li>
          ))}
        </ul>
        <p className="max-w-[64ch] text-sm text-ink-2">
          Validated for colour-vision deficiency in both themes. Built-in explanations use solid lines, SHAP dashed and LIME dotted, so
          every chart still reads in greyscale; every chart also has a table view.
        </p>
      </Section>

      <Section title="States">
        <div className="grid gap-6 lg:grid-cols-3">
          <EmptyState title="No runs yet">Upload a CSV or pick a benchmark, then start a run to see its dashboard here.</EmptyState>
          <ErrorState title="The target column has only one class">
            Every row in “outcome” is “no”. Choose a different column, or a threshold that splits the values.
          </ErrorState>
          <ChartSkeleton height={180} />
        </div>
      </Section>
    </div>
  )
}
