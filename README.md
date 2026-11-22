# XAI Stability Studio

**Built-in versus post-hoc explanations under progressive data degradation.**

Do model explanations stay stable when the training data get worse? This repository holds a controlled study
comparing the built-in explanations of interpretable models (Logistic Regression, a shallow Decision Tree, the
Explainable Boosting Machine) with TreeSHAP and LIME explanations of Random Forest and XGBoost when the training
data are degraded by missing values, Gaussian noise and both. It also holds **XAI Stability Studio**, a web app
that shows the study's answers and runs the same tests on your own CSV.

Capstone project for AID0404 – Capstone AI Based Project, Advanced Diploma in Artificial Intelligence and Data
Science, Distance Learning Centre Ltd., Colombo (Batch 24.1, 2026).

![Overview page](docs/screenshots/phase5/overview-light.png)

## Results

<!-- results:start -->
_Generated from `study/results/summary.json` by `report/readme_results.py`._

3 UCI datasets × 12 scenarios × 10 repeats = **360 training runs**,
7 model–explanation configurations, each compared with its own clean baseline.

- **RQ1 – performance barely moves.** The largest mean relative F1 drop in any scenario was
  3.1%.
- **RQ2 – explanations do.** Configurations differ significantly in stability (Friedman χ² = 147.2,
  33 blocks). Mean Spearman ρ against the clean baseline:

| Rank | Configuration | Family | Mean ρ |
|---:|---|---|---:|
| 1 | RF-SHAP | Post-hoc | 0.952 |
| 2 | RF-LIME | Post-hoc | 0.937 |
| 3 | LR-coef | Built-in | 0.906 |
| 4 | EBM | Built-in | 0.880 |
| 5 | XGB-LIME | Post-hoc | 0.839 |
| 6 | XGB-SHAP | Post-hoc | 0.838 |
| 7 | DT-imp | Built-in | 0.611 |

- **RQ3 – explanations change faster than predictions** for 7 of 7
  configurations (median loss ratio 22.2×); 27.1–45.8% of
  unchanged predictions came with a changed local explanation.
- **RQ4 – best trade-off:** RF-SHAP in 7 of 11 degraded scenarios.

Pre-registered hypotheses:

- **H1** – partly supported
- **H2** – partly supported
- **H3** – supported
<!-- results:end -->

The full write-up, with every figure, table and statistical test, is in
[`report/Final_Report.docx`](report/Final_Report.docx) ([PDF](report/Final_Report.pdf)).

## Run it

### With Docker

```bash
docker compose up --build
```

Then open <http://localhost:3000>. The API runs on <http://localhost:8000> (OpenAPI docs at `/docs`). Uploaded
files and custom runs are kept in the `studio-data` volume and deleted after 7 days.

### For development

Needs [uv](https://docs.astral.sh/uv/) and Node.js 24.

```bash
make install                     # Python workspace + frontend packages
make api                         # API on :8000
cd frontend && npm run dev       # web app on :3000 (second terminal)
```

Settings are environment variables; see [`.env.example`](.env.example).

## Reproduce the study and the report

```bash
make study     # tune, then 3 datasets × 12 scenarios × 10 repeats, then analyse (slow: the full study)
make analyze   # re-run the analysis only, from the cached runs
make tiny      # a small smoke-test study
make report    # verify references, draw diagrams, build report/Final_Report.docx (needs Word for the TOC)
```

Every number in the web app, this README and the report is read from the files the engine writes to
`study/results/`. Runs are seeded by dataset, scenario and repeat, and cached under a fingerprint of every setting
that affects them.

## Tests

```bash
make test        # engine, API (pytest) and front-end unit tests (Vitest)
make e2e         # Playwright: upload → run → dashboard → PDF, plus axe accessibility checks on every page
make lint        # Ruff, ESLint, Prettier
make typecheck   # mypy and TypeScript
make lighthouse  # needs the app running; fails under 90 in any category
```

CI runs all of these except Lighthouse on every push, and builds and starts the Docker images.

## Repository layout

| Path | What it is |
|---|---|
| `engine/xaistab` | Experiment engine: degradation, models, explanations, metrics, statistics, analysis, CLI |
| `backend/app` | FastAPI service: datasets, previews, job queue, live progress, PDF and zip export |
| `frontend` | Next.js web app (nine pages) |
| `study/` | Study configuration, results (`summary.json`, tables, figures) and pilot reference |
| `report/` | Report builder, verified references, evidence files and the generated report |
| `data/raw` | Cached UCI datasets (see `data/raw/SOURCES.md`) |
| `docs/` | Plan, security review, screenshots |

## Data, licence and citation

The datasets come from the UCI Machine Learning Repository under CC BY 4.0: Breast Cancer Wisconsin (Diagnostic),
Heart Disease (Cleveland) and Wine Quality (red). Two of them are medical; the models here are for methodological
research only and must not be used for diagnosis.

Code is released under the [MIT licence](LICENSE). If you use this work, please cite it using
[`CITATION.cff`](CITATION.cff).

**Team:** Dilan Peries, Vishantha R. Gunawardena, Chathurika Wanniarachchi, Yasanda A. Ranasinghe.
**Lecturer:** Mr. Ravindu Bandara.

Claude Code (Anthropic) was used as a programming and drafting assistant; the team reviewed the code, the analysis
and the text. See the report's acknowledgements and [`docs/SECURITY.md`](docs/SECURITY.md) for known limits.
