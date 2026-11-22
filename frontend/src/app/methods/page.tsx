import type { Metadata } from "next"

import { PageHeader } from "@/components/kit/page-header"

export const metadata: Metadata = {
  title: "Methods & glossary",
  description: "Plain-English explanations of SHAP, LIME, EBM, Spearman ρ, Kendall's W and the other terms used in XAI Stability Studio.",
}

const STEPS = [
  ["Split", "Each repeat splits the data 70/30, keeping the class balance. The 30% test set is never changed."],
  ["Damage", "A copy of the training split gets missing values, noise or both. The clean copy is the baseline."],
  ["Train and explain", "Every model is trained on the clean and on the damaged copy with the same settings and seed, then explained."],
  ["Compare", "Each damaged run's explanation is compared with its own clean baseline; accuracy is measured on the clean test set."],
]

const TERMS: [string, string, string][] = [
  [
    "Built-in explanation",
    "An explanation that is part of the model, such as a logistic-regression weight or an EBM curve.",
    "It needs no second tool, so it cannot disagree with the model.",
  ],
  [
    "Post-hoc explanation",
    "An explanation computed after training by a separate tool that probes the model.",
    "It works on any model, but adds its own assumptions and randomness.",
  ],
  [
    "SHAP (TreeSHAP)",
    "Splits a prediction fairly among the features using Shapley values from game theory; TreeSHAP computes them exactly for tree models.",
    "Deterministic for a given tree model, so any change comes from the model.",
  ],
  [
    "LIME",
    "Explains one prediction by fitting a small linear model to random samples around that row.",
    "Its random sampling can change the answer on its own; the study measures that floor.",
  ],
  [
    "EBM",
    "Explainable Boosting Machine: one learned curve per feature, added together.",
    "As accurate as many black boxes on tabular data, while staying readable.",
  ],
  [
    "Spearman ρ",
    "Rank correlation between two importance orderings. 1 is the same order, 0 is unrelated.",
    "The main stability measure: did the most important features stay the most important?",
  ],
  [
    "Top-5 Jaccard",
    "Overlap of the five most important features in two explanations, from 0 (none shared) to 1 (identical).",
    "Captures whether the headline features survive, ignoring their exact order.",
  ],
  [
    "Cosine similarity",
    "How closely two importance vectors point the same way, from 0 to 1.",
    "Sensitive to the size of shares, not only their order.",
  ],
  [
    "Kendall's W",
    "Agreement among several rankings, from 0 (none) to 1 (identical).",
    "Shows whether repeats on different splits agree, before any damage.",
  ],
  [
    "Decoupling",
    "The prediction stayed the same while the explanation changed: top feature changed, or top-3 overlap fell below 0.5.",
    "The case a user cannot see from accuracy alone.",
  ],
  [
    "MCAR and MAR",
    "Missing completely at random, or missing at a rate that depends on another observed feature.",
    "MAR is closer to real data, where some groups have more gaps.",
  ],
  [
    "AUDC",
    "Area under the stability-versus-damage curve, scaled so 1 means no loss at any level.",
    "One number per configuration for a whole damage family.",
  ],
  [
    "Friedman and Nemenyi tests",
    "Compare several configurations across many conditions using ranks; Nemenyi says which pairs differ.",
    "The standard way to compare methods over many datasets (Demšar, 2006).",
  ],
  [
    "Wilcoxon signed-rank with Holm",
    "A paired test for two configurations; Holm adjusts p-values for running several tests.",
    "Used for the planned comparisons such as EBM vs XGBoost + SHAP.",
  ],
]

export default function MethodsPage() {
  return (
    <>
      <PageHeader title="Methods & glossary" lede="How the study works, and what the terms on the other pages mean, in plain English." />
      <div className="grid gap-12 lg:grid-cols-[minmax(0,13rem)_minmax(0,1fr)]">
        <nav aria-label="On this page" className="self-start lg:sticky lg:top-8">
          <ul className="flex flex-wrap gap-x-4 gap-y-2 text-sm lg:flex-col">
            <li>
              <a href="#how" className="text-signal underline-offset-4 hover:underline">
                How the study works
              </a>
            </li>
            <li>
              <a href="#glossary" className="text-signal underline-offset-4 hover:underline">
                Glossary
              </a>
            </li>
            <li>
              <a href="#limits" className="text-signal underline-offset-4 hover:underline">
                Limits
              </a>
            </li>
          </ul>
        </nav>
        <div className="flex max-w-[72ch] flex-col gap-14">
          <section id="how" aria-labelledby="how-h" className="flex flex-col gap-5">
            <h2 id="how-h" className="text-[length:var(--text-xl)] font-semibold">
              How the study works
            </h2>
            <ol className="flex flex-col gap-4">
              {STEPS.map(([t, d], i) => (
                <li key={t} className="grid grid-cols-[2rem_minmax(0,1fr)] gap-3">
                  <span className="font-display font-semibold text-signal">{i + 1}</span>
                  <div>
                    <p className="font-medium text-ink">{t}</p>
                    <p className="text-ink-2">{d}</p>
                  </div>
                </li>
              ))}
            </ol>
            <p className="text-ink-2">
              Every explanation becomes a set of feature shares that add up to 1, with one-hot columns summed back to the original feature.
              That puts built-in, SHAP and LIME explanations on one scale.
            </p>
          </section>
          <section id="glossary" aria-labelledby="gl-h" className="flex flex-col gap-5">
            <h2 id="gl-h" className="text-[length:var(--text-xl)] font-semibold">
              Glossary
            </h2>
            <dl className="flex flex-col divide-y divide-rule border-y border-rule">
              {TERMS.map(([term, meaning, why]) => (
                <div key={term} className="grid gap-1 py-4 sm:grid-cols-[12rem_minmax(0,1fr)] sm:gap-6">
                  <dt className="font-display font-semibold text-ink">{term}</dt>
                  <dd className="flex flex-col gap-1">
                    <span className="text-ink">{meaning}</span>
                    <span className="text-sm text-ink-2">{why}</span>
                  </dd>
                </div>
              ))}
            </dl>
          </section>
          <section id="limits" aria-labelledby="lim-h" className="flex flex-col gap-3">
            <h2 id="lim-h" className="text-[length:var(--text-xl)] font-semibold">
              Limits
            </h2>
            <ul className="flex list-disc flex-col gap-2 pl-5 text-ink-2">
              <li>Three small-to-medium tabular datasets with binary targets; results may differ on large or non-tabular data.</li>
              <li>
                Damage is simulated (MCAR, MAR, Gaussian noise). Real-world patterns such as values missing because of their own size, or
                wrong labels, were not studied.
              </li>
              <li>A stable explanation is not necessarily a correct one. The study measures stability, not faithfulness.</li>
              <li>
                A fuzzy rule-based model was planned but left out: the library tested is AGPL-licensed, which conflicts with this
                project&apos;s MIT licence.
              </li>
              <li>This is a research prototype. Do not use it for clinical or other high-stakes decisions.</li>
            </ul>
          </section>
        </div>
      </div>
    </>
  )
}
