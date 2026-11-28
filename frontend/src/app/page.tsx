import Link from "next/link"

import { StabilityCurves } from "@/components/charts/stability-curves"
import { Readout } from "@/components/kit/readout"
import { Verdict } from "@/components/kit/verdict"
import { buttonVariants } from "@/components/ui/button"
import { findings, fmt, HYPOTHESIS_TEXT, summary } from "@/lib/study"

export default function OverviewPage() {
  const { rq1, rq2, rq3, rq4, meta, hypotheses } = summary
  const top = rq2.ranking[0]
  const bottom = rq2.ranking[rq2.ranking.length - 1]
  const bestCounts = rq4.best_per_scenario.reduce<Record<string, number>>((acc, r) => ({ ...acc, [r.cfg]: (acc[r.cfg] ?? 0) + 1 }), {})
  const [bestCfg, bestN] = Object.entries(bestCounts).sort((a, b) => b[1] - a[1])[0]
  const fr = rq2.friedman_stability

  const answers = [
    {
      q: "Does accuracy fall as data get worse?",
      figure: fmt.pct(rq1.max_mean_f1_drop_pct),
      caption: "largest mean F1 drop",
      tab: "performance",
    },
    {
      q: "Which explanations stay stable?",
      figure: `${top.cfg} ${fmt.rho(top.spearman)}`,
      caption: `most stable; ${bottom.cfg} least at ${fmt.rho(bottom.spearman)}`,
      tab: "stability",
    },
    {
      q: "Do explanations move while predictions hold?",
      figure: `${rq3.n_faster} of ${rq3.n_configs}`,
      caption: "configurations lost stability faster than F1",
      tab: "decoupling",
    },
    {
      q: "Which setup gives the best trade-off?",
      figure: bestCfg,
      caption: `best in ${bestN} of ${rq4.best_per_scenario.length} degraded scenarios`,
      tab: "trade-off",
    },
  ]

  return (
    <div className="flex flex-col gap-16 lg:gap-20">
      {/* Stat-Led hero: the question, then the number and the words that complete it */}
      <section aria-labelledby="hero-q" className="grid gap-10 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] lg:gap-14">
        <div className="flex flex-col gap-8">
          <h1 id="hero-q" className="max-w-[18ch] text-[length:var(--text-display)] font-semibold tracking-[-0.03em]">
            Do explanations hold up when the data get worse?
          </h1>
          <p className="max-w-[50ch] text-lg leading-relaxed text-ink-2">
            A computer learns to make predictions from examples. What happens to its reasons for a prediction when some of those examples
            have gaps or mistakes?
          </p>
          <div className="flex flex-col gap-3 border-l-2 border-signal pl-5">
            <p className="tnum font-display text-[length:var(--text-figure)] leading-none font-semibold tracking-[-0.045em] text-ink">
              {fmt.ratio(rq3.median_loss_ratio)}
            </p>
            <p className="max-w-[30ch] font-display text-[length:var(--text-lg)] leading-snug font-semibold text-ink">
              Explanations moved {Math.round(rq3.median_loss_ratio)} times more than accuracy.
            </p>
            <p className="max-w-[58ch] text-sm text-ink-2">
              Median ratio of explanation-stability loss to F1 loss, across {rq3.n_configs} model–explanation configurations,{" "}
              {Object.keys(meta.datasets).length} datasets and {meta.scenarios.length - 1} kinds of damaged training data. The models kept
              predicting well; what they said about <em>why</em> changed.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link href="/findings" className={buttonVariants()}>
              Read the findings
            </Link>
            <Link href="/data" className={buttonVariants({ variant: "outline" })}>
              Test your own data
            </Link>
          </div>
        </div>

        <aside
          aria-labelledby="try-study"
          className="flex flex-col gap-5 self-start rounded-[var(--radius-panel)] border border-rule bg-paper-2 p-6 lg:mt-3"
        >
          <h2 id="try-study" className="text-[length:var(--text-lg)] font-semibold">
            Trying the studio for the first time?
          </h2>
          <p className="text-ink-2">
            You can run a small experiment with a table of fictional patients. Start by saving the sample file to your device.
          </p>
          <a download href="/sample_patients.csv" className={buttonVariants({ variant: "outline", className: "self-start" })}>
            Download sample CSV
          </a>
          <p className="border-t border-rule pt-4 text-sm text-ink-2">
            Joining a test session? Keep the file handy. Your host will give you one task at a time.
          </p>
          <details className="border-t border-rule pt-4">
            <summary className="cursor-pointer font-display font-semibold text-ink">Study hypotheses</summary>
            <ol className="flex flex-col divide-y divide-rule">
              {hypotheses.map((h) => (
                <li key={h.id} className="flex flex-col gap-2 py-4 first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-3">
                    <span className="font-display font-semibold text-ink">{h.id}</span>
                    <Verdict value={h.verdict} />
                  </div>
                  <p className="text-sm text-ink-2">{HYPOTHESIS_TEXT[h.id]}</p>
                </li>
              ))}
            </ol>
            <p className="text-xs text-faint">Rules fixed before the tuned study ran. See Research findings for the tests.</p>
          </details>
        </aside>
      </section>

      {/* The four answers as a spec sheet, not a card grid */}
      <section aria-labelledby="answers">
        <h2 id="answers" className="mb-6 text-[length:var(--text-xl)] font-semibold">
          The four questions, answered
        </h2>
        <dl className="grid border-t border-rule sm:grid-cols-2">
          {answers.map((a, i) => (
            <div
              key={a.q}
              className={["flex flex-col gap-2 border-b border-rule py-6", i % 2 === 0 ? "sm:border-r sm:pr-8" : "sm:pl-8"].join(" ")}
            >
              <dt className="text-sm text-ink-2">
                <span className="mr-2 font-display font-semibold text-ink">RQ{i + 1}</span>
                {a.q}
              </dt>
              <dd className="flex flex-col gap-1">
                <span className="tnum font-display text-[length:var(--text-xl)] font-semibold text-ink">{a.figure}</span>
                <span className="text-sm text-ink-2">{a.caption}</span>
                <Link href={`/findings?tab=${a.tab}`} className="mt-1 w-fit text-sm text-signal underline-offset-4 hover:underline">
                  See the evidence for RQ{i + 1}
                </Link>
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-label="Stability under missing values">
        <StabilityCurves
          series={findings.stability_curves.missing}
          title="Explanation stability as training data lose values"
          summary={rq2.answer}
          xLabel="Missing cells in training data (%)"
          howToRead={
            <>
              Each line is one model–explanation pair. The value is the Spearman rank correlation between the feature ranking from the
              damaged training data and the ranking from the clean data, for the same split and seed. 1.0 means the explanation ranked
              features exactly as before; lower means it changed. Points are means over 3 datasets × 10 repeats; the tooltip and table show
              95% bootstrap intervals.
            </>
          }
        />
      </section>

      {/* The page's one dark beat */}
      <section
        aria-labelledby="how"
        className="-mx-4 rounded-none bg-graphite px-4 py-12 text-graphite-ink sm:-mx-8 sm:px-8 lg:mx-0 lg:rounded-[var(--radius-panel)] lg:px-12"
      >
        <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] lg:items-end">
          <div className="flex flex-col gap-4">
            <h2 id="how" className="text-[length:var(--text-xl)] font-semibold text-graphite-ink">
              Every number here comes from one reproducible run.
            </h2>
            <p className="max-w-[52ch] text-graphite-muted">
              Models were tuned once on clean data and frozen. Each scenario damages only the training split; the test set stays clean, so
              changes come from the data, not the evaluation.
              {fr && ` Configurations differed in stability (Friedman χ² = ${fr.chi2.toFixed(1)}, ${fmt.p(fr.p)}).`}
            </p>
          </div>
          <dl className="grid grid-cols-2 gap-6 sm:grid-cols-4 [&_dd]:text-graphite-ink [&_dt]:text-graphite-muted">
            <Readout label="Datasets" value={String(Object.keys(meta.datasets).length)} />
            <Readout label="Scenarios" value={String(meta.scenarios.length)} />
            <Readout label="Repeats each" value={String(meta.repeats)} />
            <Readout label="Training runs" value={String(meta.n_jobs)} />
          </dl>
        </div>
      </section>
    </div>
  )
}
