# PLAN — XAI Stability Studio (Phase 0)

Status: **approved 21 Nov 2026 ("use defaults")**. Decisions taken:

| Q | Decision |
|---|---|
| 1 | Repo `xai-stability-studio` on your personal GitHub account, **private** until you say otherwise. Creating it still needs your go-ahead in Phase 9 |
| 2 | MIT; all four team members as authors in `CITATION.cff` |
| 3 | Local + `docker compose` only; live deployment deferred (report: future work) |
| 4 | Try `ex-fuzzy`, ≤ 1 day timebox. **Outcome (21 Nov): technically feasible but AGPL-3.0 licensed → dropped, recorded as a limitation** |
| 5 | SUS only if you supply responses; otherwise the report says it was not run |
| 6 | No deadline given; format = proposal format (master prompt §8) |
| 7a–d | 100 local instances; §3 verdict rules as written; refit floor added; coded wireframes replace Figma (deviation noted) |
| 8 | Install GitHub CLI via winget; Docker verified in CI only |
Sources read in full: `MASTER_PROMPT.md`, `Final_Capstone_Research_Proposal.docx` (all 28 sections), `reference/pilot_engine/run_experiments.py`, `analyze.py`, pilot `results/tables/*`, pilot README.

---

## 1. Environment check (21 Nov 2026)

| Tool | Found | Action |
|---|---|---|
| Python | 3.14.2 (default), **3.12** also installed | Use 3.12 via `uv` (shap / interpret / lime wheels are safest on 3.12) |
| uv | 0.10.10 | Lockfile = `uv.lock` |
| Node / npm | 24.18.1 / 11.16.0 (current LTS) | `package-lock.json` |
| git | 2.53 | OK |
| **gh** | **missing** | Needed for Phase 9 (repo create, release). See Q8 |
| **Docker** | **missing** | `docker-compose.yml` can be written but not run locally; CI will build the images. See Q8 |
| CPU | 20 logical cores | Full study is cheap (see §4) |

Skills found and to be read in full before the phase that uses them:

| Skill | Phase | Status |
|---|---|---|
| `hallmark` | 4–6 (all UI) | Installed; skimmed for planning, full read before Phase 4 |
| `frontend-design` | 4–5 | Installed (official plugin) |
| `dataviz` | 1–2 figures, 5 charts | Installed |
| `docx` | 8 | Installed |
| `vibesec-skill` | 7 | Installed |
| `e2e-testing` (Playwright) | 5 | Installed. `webapp-testing` is **not** installed; `e2e-testing` covers it |
| `humanizer`, `avoid-ai-writing` | 8–9 (light prose pass, numbers/citations untouched) | Installed |
| `ponytail` | 1–7 code only | Installed and active; off for the report |
| GitHub tooling | 9 | No `gh` CLI yet |

---

## 2. Gaps and conflicts found between the proposal, the master prompt and the pilot

These need a decision or a note in the final report. My recommendation is in **bold**.

1. **Local stability sample size.** Proposal §18 says "mean top-3 Jaccard over **100** fixed test instances". Pilot used 25 (LIME cost). With 20 cores the full study stays under ~30 min at 100 (§4). **Use 100, matching the proposal** (Q7a).
2. **"Six configurations" vs seven.** The proposal counts models ("four interpretable + two black-box"); the master prompt counts explanation configurations (7, or 8 with fuzzy). No conflict, but the report must say clearly: 5 (or 6) models → 7 (or 8) model–explanation configurations.
3. **S11 (MCAR 20% + KNN imputation)** is in the master prompt and proposal §19 C6, but not in proposal Table 4. Keep it; the report's methodology table lists S0–S11.
4. **Figma wireframes** were promised (proposal §17.2, §24). Figma needs sign-in here. **Substitute: coded design system + page wireframes rendered in the browser, screenshots sent to you in Phase 4; report notes the deviation** (Q7d).
5. **Hyperparameter tuning data.** "Tune once on clean data by 5-fold CV" must not touch any test fold. **Tune on the clean training split of repeat 0 only, freeze, reuse for all repeats and scenarios.** Documented in the report.
6. **Model-fit randomness.** RF, XGB (subsample) and EBM (bagging) are stochastic. The pilot fixed the model seed per repeat, so S0 vs Sx differ only by data — correct. I'll keep that and also add a cheap **"refit floor"** at S0 (same clean data, different model seed) next to the LIME floor, so the report can separate model randomness from data effects too. ~2% extra runtime.
7. **Python `hash()` seeds** — pilot already avoids `hash()` (uses `1000*seed + scenario_index`), but the RNG ignores the dataset index, so all three datasets share a degradation stream. Fix: seed = `SeedSequence([dataset_idx, scenario_idx, repeat])`.
8. **MAR driver** — pilot used the first numeric column. Rule: **driver = numeric feature with the highest |point-biserial r| with the target on the clean training split**; split at its median; missing probability 1.5·p above / 0.5·p below so the overall rate ≈ 20%; driver column never masked. Test checks the realised rate is 20% ± 1.5 pp and the group rates differ by design.
9. **One-hot grouping bug risk** — pilot matched by `startswith(c + "_")`, which breaks when one feature name is a prefix of another (e.g. `cp` vs `cp_x`). Fix: map from the `OneHotEncoder`'s own `feature_names_in_` / categories, not string prefixes. Tested.
10. **Spearman on constant vectors** (DT often uses 1–3 features → many ties/zeros; a vector can be all-zero) returns NaN. Rule: ties handled by average rank; all-zero vector → stability recorded as 0 and counted, not dropped. Documented.
11. **Decoupling threshold** — new rule from the master prompt (top-1 changed OR top-3 Jaccard < 0.5), plus a sensitivity table at "any top-3 change" (pilot rule) and Jaccard < 0.34.
12. **Friedman blocks are not fully independent** (33 blocks share baselines and nested levels). Standard practice (Demšar 2006) but listed as a limitation.
13. **WeasyPrint needs GTK on Windows.** **Use ReportLab for the per-run PDF.**
14. **PDF/report TOC page numbers** — python-docx writes a TOC field that Word fills on open. If LibreOffice is available I'll refresh it headless; otherwise the report opens with "update fields" once. Checked in Phase 8.
15. **Pilot `wine_quality.csv`** contained both colours with a `color` column; `ucimlrepo` id 186 returns both colours too, so the red filter + `drop_duplicates` stays. Row count after dedup will be logged, not assumed (~1,359).

---

## 3. Hypothesis verdict rules — to fix **before** the tuned run (Q7b)

Writing these down before seeing the results keeps the verdicts honest. Primary metric = global Spearman ρ vs the same repeat's S0. "Level" = one degraded scenario, pooled over datasets and repeats. α = 0.05, Holm-corrected within each hypothesis.

- **H1** (EBM and LR more stable than LIME at every level). For each of the 4 pairs {EBM, LR} × {RF-LIME, XGB-LIME}: Wilcoxon over the 33 blocks + direction at each of the 11 levels.
  *Supported*: all 4 pairs favour the built-in side, Holm-significant, and the built-in mean is higher at every level. *Partly*: at least one pair meets that. *Not supported*: none.
- **H2** (TreeSHAP ≈ EBM at low degradation, diverges at high). Low = S1, S2, S5, S6; high = S3, S4, S7, S9. For RF-SHAP and XGB-SHAP separately vs EBM:
  *comparable at low* = |mean Δρ| < 0.05 **and** Wilcoxon not significant on the low blocks; *diverges at high* = |mean Δρ| at high > |mean Δρ| at low **and** Wilcoxon significant on the high blocks.
  *Supported*: both SHAP configs meet both conditions. *Partly*: one config, or one condition for both. *Not supported*: otherwise.
- **H3** (stability declines faster than performance, all configs). Per block: stability loss = (1 − ρ)·100; performance loss = relative F1 drop %. Paired one-sided Wilcoxon (stability loss > F1 loss) per configuration.
  *Supported*: all 7 configs significant. *Partly*: ≥ 1. *Not supported*: none.
  Caveat in the report: the two losses are on different scales; a secondary check uses AUDC of ρ vs AUDC of F1/F1₀.

`summary.json` stores each verdict with the statistic, p, Holm p, effect size (matched-pairs rank-biserial r) and the rule text that produced it.

---

## 4. Runtime estimate (full study)

Pilot: 360 jobs ≈ 960 CPU-seconds (≈ 2.7 s/job, 25 LIME instances, untuned).
Final per job: 100 local instances (×4 LIME), permutation importance (10 repeats × 5 models), refit floor at S0, tuned models (possibly larger forests). Estimate 15–30 s/job → 360 jobs ≈ 1.5–3 CPU-hours → **≈ 5–15 min on 18 workers**, plus tuning (once, ≈ 5 min). Re-runs resume from the per-job cache.

---

## 5. Phases (gate = tests green + summary to you + Conventional Commit)

| # | Deliverable | Done when | Main risks |
|---|---|---|---|
| 0 | `PLAN.md` + your answers | You approve | — |
| 1 | `engine/xaistab` (data, degrade, preprocess, models, tuning, explain, metrics, stats, experiment, report_data, cli, config) + pytest | ≥ 90% coverage; tiny study (breast cancer, 2 repeats, 3 scenarios) runs; mypy clean | SHAP output shapes across versions; EBM term→feature mapping; determinism across processes |
| 2 | Tuned 3 × 12 × 10 study → `study/results/` tables, figures (PNG + UI JSON), `summary.json` with RQ answers + H1–H3 verdicts; `make study` | Reproduces from clean clone; differences vs pilot (§2.8 of master prompt) explained in a short `study/results/NOTES.md` | Fuzzy timebox (≤ 1 day) if you say yes |
| 3 | FastAPI backend: 13 endpoints, process-pool jobs, SQLite/`DATABASE_URL`, SSE, uploads, cost guard, ReportLab PDF, zip export | Backend tests pass; OpenAPI complete | Cancelling a running process-pool job cleanly; SSE in tests |
| 4 | Design system per `hallmark` + `frontend-design`: tokens, light/dark, base components, wireframes of 9 pages | **You approve screenshots** | Taste — that's why it's a gate |
| 5 | Next.js app, 9 pages wired to the API | tsc, ESLint, Prettier, Vitest, Playwright e2e (upload → run → dashboard → PDF), axe on every page | Chart accessibility (text summaries, non-colour encodings) |
| 6 | Optimise: code-split chart pages, static findings JSON, caching | Lighthouse ≥ 90 ×4 on Overview + Findings; LHCI report | — |
| 7 | Harden: `vibesec` audit, headers/CORS/upload review, `pip-audit`, `npm audit`, secret scan | No high/critical | Transitive npm advisories |
| 8 | `report/Final_Report.docx` built by script from `summary.json`/CSVs; literature DOIs verified via Consensus/Inciteful | Opens cleanly; every RQ answered with figure + table + test | TOC refresh (§2 item 14) |
| 9 | README (generated findings), docs, CITATION.cff, CI green, push, tag `v1.0.0`, release notes | Repo live, CI green | Needs `gh` or a token-less HTTPS push you approve |

A cross-check test (Phase 5) asserts that every benchmark number the UI shows equals `study/results/summary.json`.

---

## 6. Repository layout

As in the master prompt §3, with these specifics:

```
xai-stability-studio/
├─ engine/        pyproject.toml (package xaistab), xaistab/*.py, tests/
├─ study/         config.yaml, results/{tables,figures,ui,summary.json,NOTES.md}, results/cache/ (git-ignored)
├─ backend/       app/{main,jobs,db,schemas,settings}.py, routers/, services/, tests/
├─ frontend/      Next.js App Router, src/{app,components,lib,styles}, tests/, e2e/
├─ report/        build_report.py, figures/, Final_Report.docx (generated)
├─ docs/          user-guide.md, architecture.md, screenshots/
├─ data/raw/      cached UCI CSVs + SOURCES.md (source, licence CC BY 4.0, download date)
├─ docker-compose.yml  Makefile  .github/workflows/ci.yml
└─ README.md  LICENSE  CITATION.cff  .gitignore  .env.example  uv.lock
```

The handoff package stays outside the repo (`../_handoff/`); the pilot is referenced, not copied.

---

## 7. Questions for you

**From master prompt §11**
1. GitHub repo name (`xai-stability-studio`?), owner (your personal account or an organisation?), visibility (public / private)?
2. Licence (MIT?). List all four team members as authors in `CITATION.cff`?
3. Live deployment (Vercel + Render/Railway), or local / `docker compose` only?
4. Try the fuzzy classifier (≤ 1 day timebox) or drop it now?
5. Will you run a SUS usability test with classmates? (If yes, you supply the responses; I add the scoring script and report section.)
6. Report deadline, and any formatting rules from the lecturer beyond the proposal's format?

**Added from the review above**
7a. Local stability on **100** test instances (proposal) instead of 25 (pilot)? *(Recommended: 100.)*
7b. Approve the pre-registered H1–H3 verdict rules in §3, or change thresholds (e.g. the 0.05 "comparable" margin)?
7c. Add the cheap model "refit floor" at S0 (§2 item 6)? *(Recommended: yes.)*
7d. OK to replace Figma wireframes with coded wireframes + screenshots, noted as a deviation in the report?
8. Tooling: may I install the GitHub CLI (`winget install GitHub.cli`, then you run `gh auth login`)? Do you want Docker Desktop installed to test `docker compose` locally, or is CI-only verification enough?
