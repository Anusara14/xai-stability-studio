# Notes on the final study

Numbers are in `summary.json`, `tables/` and the generated `pilot_comparison.md`. This file explains them; it
deliberately contains no hand-typed results.

## How to reproduce

```bash
make study          # tunes (once), runs 3 datasets × 12 scenarios × 10 repeats = 360 jobs, analyses
make analyze        # re-analyses the cached jobs only
uv run python study/compare_pilot.py   # regenerates pilot_comparison.md
```

Jobs are cached under `study/results/cache/<fingerprint>/` (git-ignored). The fingerprint hashes every setting
that changes a job's output plus the engine version, so a changed setting never reuses stale jobs.

## Why the final study differs from the pilot (master prompt §2.8)

1. **Tuning.** All five models were tuned once per dataset on the clean repeat-0 training split
   (`tuned_params.json`). Every dataset chose `C = 0.1` for Logistic Regression, i.e. stronger L2 regularisation
   than the pilot's `C = 1`. Shrunken coefficients move less when the training data change, which is the main
   reason LR-coef stability rose. The decision tree chose depth 2–3 instead of 4; fewer splits leave fewer chances
   for a split to flip, which raised DT-imp stability, although it remains the least stable configuration.
2. **Decoupling rule.** The pilot counted any change in the top-3 set; the final study counts a change when the
   top-1 feature changes or top-3 Jaccard < 0.5 (master prompt §2.5). The pilot rule is kept as `decoupling_any`
   and a stricter top-1-only rule as `decoupling_top1` (table T9). Top-3 Jaccard only takes the values
   0, 0.2, 0.5 and 1, so thresholds between 0.2 and 0.5 are equivalent; that is why the third variant is top-1 only.
3. **Local sample.** 100 fixed test instances per repeat (proposal §18) instead of 25.
4. **What did not change.** The ordering at the top (RF-SHAP, then RF-LIME), the significant EBM > XGB-SHAP and
   EBM > XGB-LIME differences, EBM < RF-SHAP, the position of DT-imp at the bottom, and a Friedman χ² of the same
   size. The pilot's main qualitative conclusion therefore holds after tuning.
5. **One planned comparison changed.** LR-coef vs XGB-SHAP was not significant in the pilot; after tuning, LR-coef is
   significantly more stable (consequence of point 1).

## Things the report must say

- **H2 is close to its pre-registered margin.** RF-SHAP's low-degradation gap to EBM is just above the 0.05
  margin, so "comparable at low" fails for RF-SHAP by a small amount. The rule was fixed before the run (PLAN §3)
  and is reported as written.
- **H3's two losses are on different scales** ((1 − ρ)·100 vs relative F1 drop %). The AUDC columns in T5 give
  a scale-free secondary view and point the same way.
- **Permutation importance (T11) is less stable than TreeSHAP for RF.** Part of RF-SHAP's stability therefore comes
  from how TreeSHAP averages over trees and the whole test set, not only from the forest itself.
- **LIME floor.** Re-running LIME with a new seed on the same S0 model changes its ranking far less than data
  degradation does (T10), so LIME's data-induced change is not just sampling noise.
- **MAR driver varies by repeat for Heart Disease** (the most target-correlated feature differs between splits);
  the rule is applied per split, as designed.
- **Performance curves use F1 as % of each repeat's own clean F1**, because absolute F1 differs widely between
  datasets (wine is imbalanced). Absolute F1 is in T3 / T3b.
- **Tuning bias.** Repeat 0's training split overlaps with test rows of other repeats, so tuning has a mild
  optimistic bias for repeats 1–9. Hyperparameters are frozen across scenarios, so the stability comparisons are
  unaffected.
- **Fuzzy classifier dropped (limitation).** `ex-fuzzy` 3.5.0 was tested on 21 Nov 2026: it installs on Python 3.12, fits deterministically for a fixed seed and exposes per-rule antecedents, so a rule-weighted importance was feasible. It was dropped because the library is licensed AGPL-3.0-or-later, which is incompatible with releasing XAI Stability Studio under MIT when the engine is served over a network. The proposal made the fuzzy model conditional on feasibility (§16, §22), so the core comparison is unaffected; the report lists this under limitations and future work.
