"use client"

/**
 * The experiment being configured across Datasets → Degradation lab → Models → Run.
 * Kept in localStorage as a per-viewer convenience; if storage is unavailable it lives for the tab.
 */
import { useSyncExternalStore } from "react"

import type { Column, ExperimentIn, ModelId, ScenarioIn, Target } from "./api"

export interface DraftDataset {
  id: string
  name: string
  kind: "benchmark" | "upload"
  rows: number
  columns?: Column[]
}

export interface Draft {
  dataset: DraftDataset | null
  target: Target | null
  scenarios: ScenarioIn[]
  models: ModelId[]
  repeats: number
  n_local: number
  lime_samples: number
  tune: boolean
}

export const ALL_MODELS: ModelId[] = ["LR", "DT", "EBM", "RF", "XGB"]
export const EMPTY_DRAFT: Draft = {
  dataset: null,
  target: null,
  scenarios: [],
  models: ALL_MODELS,
  repeats: 3,
  n_local: 20,
  lime_samples: 300,
  tune: false,
}

const KEY = "xss-draft-v1"
const listeners = new Set<() => void>()
let memory: Draft = EMPTY_DRAFT
let loaded = false

function load(): Draft {
  if (loaded) return memory
  loaded = true
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) memory = { ...EMPTY_DRAFT, ...(JSON.parse(raw) as Partial<Draft>) }
  } catch {
    /* blocked or corrupt storage: start empty */
  }
  return memory
}

export function setDraft(update: Partial<Draft> | ((d: Draft) => Partial<Draft>)): void {
  const current = load()
  const patch = typeof update === "function" ? update(current) : update
  memory = { ...current, ...patch }
  try {
    localStorage.setItem(KEY, JSON.stringify(memory))
  } catch {
    /* keep it in memory only */
  }
  listeners.forEach((l) => l())
}

export function resetDraft(): void {
  setDraft(EMPTY_DRAFT)
}

function subscribe(l: () => void): () => void {
  listeners.add(l)
  return () => listeners.delete(l)
}

/** Server render and first client render both see EMPTY_DRAFT; the stored draft arrives after hydration. */
export function useDraft(): Draft {
  return useSyncExternalStore(subscribe, load, () => EMPTY_DRAFT)
}

export function scenarioLabel(s: ScenarioIn): string {
  const parts: string[] = []
  if (s.missing) parts.push(`${Math.round(s.missing * 100)}% missing${s.mechanism === "MAR" ? " (MAR)" : ""}`)
  if (s.noise) parts.push(`${Math.round(s.noise * 100)}% noise`)
  if (s.imputer === "knn") parts.push("KNN imputation")
  return parts.join(" + ")
}

/** Why the draft cannot run yet, in the order a user would fix it; empty when ready. */
export function missingSteps(d: Draft): string[] {
  const out: string[] = []
  if (!d.dataset) out.push("Choose a dataset")
  else if (d.dataset.kind === "upload" && !d.target?.column) out.push("Choose a target column")
  if (!d.scenarios.length) out.push("Add at least one degradation scenario")
  if (!d.models.length) out.push("Choose at least one model")
  return out
}

export function toRequest(d: Draft): ExperimentIn | null {
  if (missingSteps(d).length || !d.dataset) return null
  return {
    dataset_id: d.dataset.id,
    target: d.dataset.kind === "upload" ? d.target : null,
    models: d.models,
    scenarios: d.scenarios,
    repeats: d.repeats,
    n_local: d.n_local,
    lime_samples: d.lime_samples,
    tune: d.tune,
  }
}
