"""Build report/Final_Report.docx from the study results and the evidence files.

    uv run --group report python report/verify_refs.py   # once, or after editing references.json
    uv run --group report python report/diagrams.py
    uv run --group report python report/build_report.py  # writes the .docx (two passes for numbering)
    powershell -File report/refresh.ps1                   # Word fills the TOC and lists, exports a PDF

No result is typed by hand: every number comes from study/results, study/config.yaml or report/evidence.
"""

from __future__ import annotations

import importlib.metadata as md
import json
import platform
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from kit import ROOT, Data, Report, check, f1, f3, pct, pval, words  # noqa: E402
from results import chapter5, chapter6, chapter7  # noqa: E402
from xaistab.config import BUILT_IN, CONFIG_MODEL, CONFIGS, DEFAULT_SCENARIOS, MODELS  # noqa: E402
from xaistab.data import BENCHMARKS, load_benchmark  # noqa: E402

OUT = Path(__file__).parent / "Final_Report.docx"
SHOTS = ROOT / "docs" / "screenshots" / "phase5"
FIGS = ROOT / "study" / "results" / "figures"
TEAM = ["Dilan Peries", "Vishantha R. Gunawardena", "Chathurika Wanniarachchi", "Yasanda A. Ranasinghe"]
TITLE = (
    "Built-in versus Post-hoc Explanations: Evaluating the Stability of Interpretable-by-Design Models "
    "and SHAP/LIME Explanations Under Progressive Data Degradation"
)
MODEL_NAME = {
    "LR": "Logistic Regression",
    "DT": "Decision Tree",
    "EBM": "Explainable Boosting Machine",
    "RF": "Random Forest",
    "XGB": "XGBoost",
}
EXPLAINS = {
    "LR-coef": "|standardised coefficient|",
    "DT-imp": "Impurity-based importance",
    "EBM": "Term importance (mean |score|); local term contributions",
    "RF-SHAP": "TreeSHAP (mean |SHAP|)",
    "XGB-SHAP": "TreeSHAP (mean |SHAP|)",
    "RF-LIME": "LIME",
    "XGB-LIME": "LIME",
}


def scen_label(name: str) -> str:
    s = next(x for x in DEFAULT_SCENARIOS if x.name == name)
    if not s.missing and not s.noise:
        return "Clean baseline"
    parts = []
    if s.missing:
        parts.append(f"{round(s.missing * 100)}% missing ({s.mechanism})")
    if s.noise:
        parts.append(f"{round(s.noise * 100)}% noise")
    label = " + ".join(parts)
    return label + (", KNN imputation" if s.imputer == "knn" else "")


def sid(name: str) -> str:
    return name.split("_")[0]


def shot(name: str, ratio: float = 0.75) -> Path:
    """Top of a full-page screenshot (height = ratio × width), so a page view fits on a report page."""
    from PIL import Image  # noqa: PLC0415

    out = Path(__file__).parent / "figures" / "screens" / f"{name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(SHOTS / f"{name}.png")
    im.crop((0, 0, im.width, min(im.height, round(im.width * ratio)))).save(out)
    return out


# ---------------------------------------------------------------- front matter


def cover(r: Report) -> None:
    r.p("", after=36)
    r.p(("b", "FINAL CAPSTONE RESEARCH PROJECT"), align="center", size=17)
    r.p(("b", "Final Report"), align="center", size=13, after=18)
    r.p(("b", TITLE), align="center", size=13, after=48)
    r.p(("b", "Prepared by:"))
    for name in TEAM:
        r.p(("b", name), after=2)
    r.p("", after=12)
    r.p(("b", "Lecturer: Mr. Ravindu Bandara"), after=48)
    for line in [
        "Batch 24.1",
        "Advanced Diploma in Artificial Intelligence and Data Science",
        "AID0404 – Capstone AI Based Project",
        "Distance Learning Centre Ltd. – Sri Lanka | Colombo",
        "2026",
    ]:
        r.p(("b", line), align="center", after=2)
    r.page_break()


def abstract(r: Report, D: Data) -> None:
    S = D.S
    rk = S["rq2"]["ranking"]
    fr = S["rq2"]["friedman_stability"]
    fam = S["rq2"]["family_means"]
    m = S["meta"]
    h = {x["id"]: x["verdict"] for x in S["hypotheses"]}
    text = (
        "Explanations of machine-learning models are only useful if they stay reasonably stable when the training data "
        "are imperfect. This study compares the stability of built-in explanations from interpretable-by-design models "
        "(Logistic Regression, a shallow Decision Tree and the Explainable Boosting Machine) with post-hoc TreeSHAP and "
        "LIME explanations of Random Forest and XGBoost when the training data are progressively degraded by missing "
        "values, Gaussian noise and both together. "
        f"Three public UCI datasets, {len(m['scenarios'])} scenarios and {m['repeats']} repeats gave {m['n_jobs']} "
        f"training runs and {len(m['configs'])} model–explanation configurations, each compared with its own "
        "clean-data baseline. "
        f"Predictive performance hardly moved: the largest mean relative F1 drop was {pct(S['rq1']['max_mean_f1_drop_pct'])}. "
        f"Explanations moved much more. Configurations differed significantly in stability (Friedman χ² = {f1(fr['chi2'])}, "
        f"{pval(fr['p'])}); {rk[0]['cfg']} was the most stable (mean Spearman ρ = {f3(rk[0]['spearman'])}) and "
        f"{rk[-1]['cfg']} the least ({f3(rk[-1]['spearman'])}). Built-in configurations averaged {f3(fam['Built-in'])} "
        f"against {f3(fam['Post-hoc'])} for post-hoc ones, but explained by a common method (permutation importance) "
        "Logistic Regression was the most stable model: stability depends on the model–explainer pairing. Stability "
        "fell faster than F1 for "
        f"{S['rq3']['n_faster']} of {S['rq3']['n_configs']} configurations, with a median loss ratio of "
        f"{f1(S['rq3']['median_loss_ratio'])}×, and {pct(min(d['decoupling'] for d in S['rq3']['decoupling']))}–"
        f"{pct(max(d['decoupling'] for d in S['rq3']['decoupling']))} of unchanged predictions came with a changed "
        f"local explanation. Hypothesis H1 was {h['H1']}, H2 {h['H2']} and H3 {h['H3']}. "
        "The study also delivers XAI Stability Studio, a web system that runs the same tests on a user's own data."
    )
    n = len(text.split())
    check(n <= 250, f"abstract has {n} words")
    r.p(("b", "Abstract"), size=14, after=8)
    r.p(text, align="justify")
    r.p(
        ("b", "Keywords: "),
        "explainable AI, explanation stability, SHAP, LIME, interpretable models, missing data, noise",
    )
    r.page_break()


def acknowledgements(r: Report) -> None:
    r.p(("b", "Acknowledgements"), size=14, after=8)
    r.p(
        "We thank our lecturer, Mr. Ravindu Bandara, for his guidance on the proposal and the study design, and "
        "Distance Learning Centre Ltd. for the Advanced Diploma programme in which this project was carried out. "
        "We also thank the maintainers of the UCI Machine Learning Repository and of the open-source libraries the "
        "study depends on."
    )
    r.p(
        ("b", "Use of AI assistance. "),
        "As promised in the ethics section of the proposal, we acknowledge the use of AI tools. Literature discovery "
        "used Consensus and Inciteful. Claude Code (Anthropic) was used as a programming and drafting assistant: it "
        "helped write the experiment engine, the web system, the tests and the script that builds this report, and it "
        "drafted prose that the team reviewed and edited. All numbers in this report are inserted automatically from the "
        "files the experiment produced; none was typed by hand. Every reference was checked against its DOI record. "
        "The team takes responsibility for the design, the code, the analysis and the conclusions.",
    )
    r.page_break()


def front_lists(r: Report) -> None:
    r.toc(
        "Table of Contents",
        'TOC \\o "1-3" \\h \\z \\u',
        "Right-click and choose Update Field to build the table of contents.",
    )
    # no forced break: Word starts a new page after the TOC field's end paragraph anyway
    r.toc("List of Figures", 'TOC \\h \\z \\c "Figure"', "Update fields to build the list of figures.")
    r.p("")
    r.toc("List of Tables", 'TOC \\h \\z \\c "Table"', "Update fields to build the list of tables.")
    # no forced break: Word starts a new page after a list field anyway (it would leave a blank page)
    r.p(("b", "Abbreviations"), size=14, after=8)
    rows = [
        ("AUDC", "Area under the stability–degradation curve"),
        ("CD", "Critical difference (Nemenyi test)"),
        ("CV", "Cross-validation"),
        ("DT", "Decision Tree"),
        ("EBM", "Explainable Boosting Machine"),
        ("F1", "Harmonic mean of precision and recall"),
        ("KNN", "k-nearest neighbours"),
        ("LIME", "Local Interpretable Model-agnostic Explanations"),
        ("LR", "Logistic Regression"),
        ("MAR", "Missing at random"),
        ("MCAR", "Missing completely at random"),
        ("RF", "Random Forest"),
        ("SHAP", "SHapley Additive exPlanations"),
        ("SSE", "Server-sent events"),
        ("WCAG", "Web Content Accessibility Guidelines"),
        ("XAI", "Explainable artificial intelligence"),
        ("XGB", "XGBoost (extreme gradient boosting)"),
    ]
    r.table(
        "tab:abbr",
        "Abbreviations used in this report",
        ["Abbreviation", "Meaning"],
        rows,
        widths=[1.4, 5.3],
        align_right_from=None,
    )
    r.page_break()


# ---------------------------------------------------------------- chapters 1–4


def chapter1(r: Report, D: Data) -> None:
    r.h(1, "1 Introduction")
    r.h(2, "1.1 Background and motivation")
    r.p(
        "Machine-learning models now support decisions in healthcare, finance and public services. In these settings "
        "a prediction alone is not enough: users, auditors and regulators also need to understand why a model produced "
        "a given output. Explainable artificial intelligence (XAI) offers two broad routes. The first uses "
        "interpretable-by-design models, such as Logistic Regression, shallow decision trees and Explainable Boosting "
        "Machines, whose structure is itself the explanation. The second trains a high-performing black-box model, such "
        "as a Random Forest or XGBoost, and explains it afterwards with model-agnostic tools, most often SHAP and LIME "
        f"{r.c('lundberg2017', 'ribeiro2016')}.",
        align="justify",
    )
    r.p(
        "An explanation is only useful if it is reliable. If the features a model names as most important change "
        "substantially when the training data become slightly noisier or contain more missing values, the explanation "
        "cannot be trusted, even when accuracy stays high. Real data are rarely clean, so this question matters in "
        "practice. This project measured, under controlled and repeated conditions, how stable built-in and post-hoc "
        "explanations remain as training-data quality is progressively degraded, and what accuracy is gained or lost in "
        "exchange. It also built XAI Stability Studio, a web system that lets users run the same tests on their own "
        "data without writing code.",
        align="justify",
    )
    r.h(2, "1.2 Problem statement")
    r.p(
        "Organisations increasingly rely on explanations to justify model-supported decisions, yet training data "
        "often contain missing values and noise. Earlier work shows that post-hoc explanations can become unstable under "
        f"such conditions {r.c('stow2026', 'yadav2026')}, but it was unclear whether interpretable-by-design models "
        "give more stable explanations under the same conditions, or whether they simply trade stability for lower "
        "predictive performance. Without that evidence, practitioners cannot make an informed choice between explaining "
        "a black box and using a glass box when data quality is imperfect.",
        align="justify",
    )
    r.h(2, "1.3 Aim and objectives")
    r.p(
        "The aim was to evaluate and compare the stability of built-in explanations from interpretable-by-design "
        "models with that of post-hoc SHAP and LIME explanations of black-box models when training data are "
        "progressively degraded by missing values and noise, and to characterise the resulting trade-off between "
        "predictive performance and explanation stability. The objectives were:",
        align="justify",
    )
    r.bullets(
        [
            "to implement interpretable-by-design models (Logistic Regression, a shallow Decision Tree and an Explainable "
            "Boosting Machine) and black-box models (Random Forest and XGBoost) on public tabular classification datasets;",
            "to establish clean-data baselines for predictive performance and for built-in, SHAP and LIME explanations;",
            "to introduce controlled, progressive levels of missingness, Gaussian feature noise and their combination into "
            "the training data;",
            "to measure the change in performance and in global and local explanations at each level relative to the clean "
            "baseline;",
            "to compare explanation stability with rank-, set- and vector-based measures, separating explainer randomness "
            "from data-induced change;",
            "to identify the data-quality conditions under which each configuration offers the best accuracy–stability "
            "trade-off; and",
            "to design and build XAI Stability Studio, a web system for running these tests on new data.",
        ],
        numbered=True,
    )
    r.h(2, "1.4 Research questions and hypotheses")
    r.p(
        ("b", "Main question. "),
        "How does the stability of built-in explanations from interpretable-by-design models "
        "compare with that of post-hoc SHAP and LIME explanations of black-box models when training data are "
        "progressively degraded by missingness and noise?",
        align="justify",
    )
    r.bullets(
        [
            [
                ("b", "RQ1. "),
                "How does the predictive performance of interpretable-by-design and black-box models degrade "
                "as missingness and noise increase?",
            ],
            [
                ("b", "RQ2. "),
                "How stable are built-in explanations compared with TreeSHAP and LIME explanations under the "
                "same degradation conditions?",
            ],
            [
                ("b", "RQ3. "),
                "Does explanation stability decline faster than predictive performance, that is, do "
                "explanations change while predictions remain stable?",
            ],
            [
                ("b", "RQ4. "),
                "At which degradation levels does each configuration offer the best accuracy–stability "
                "trade-off, and do these advantages reverse as degradation increases?",
            ],
        ]
    )
    r.p(
        "Three working hypotheses were stated in the proposal. H1: built-in explanations of EBM and Logistic "
        "Regression are more stable than LIME explanations at every degradation level. H2: TreeSHAP explanations of "
        "tree ensembles are comparable in stability to EBM explanations at low degradation but diverge at high "
        "degradation. H3: for all configurations, explanation stability declines faster than predictive performance. "
        "The exact decision rule for each hypothesis was fixed before the full study was run (Section 3.9).",
        align="justify",
    )
    r.h(2, "1.5 Scope")
    r.p(
        f"The study covers binary classification on three public tabular datasets, training-time degradation (MCAR "
        f"missingness with one MAR check, Gaussian feature noise and their combination), {words(len(MODELS))} models "
        f"giving {words(len(CONFIGS))} model–explanation configurations, global and local feature-importance "
        "explanations, and a web-based research prototype. Image, text and time-series data, deep networks, label "
        "noise, adversarial attacks, missing-not-at-random mechanisms, studies of human trust and production "
        "deployment are out of scope.",
        align="justify",
    )
    r.h(2, "1.6 Structure of the report")
    r.p(
        "Chapter 2 reviews the literature and states the research gap. Chapter 3 describes the experimental "
        "method, including the repeat count and the tuned hyperparameters. Chapter 4 describes the design and "
        "implementation of XAI Stability Studio. Chapter 5 reports the results for RQ1 to RQ4, each with a figure, a "
        "table and a statistical test. Chapter 6 discusses the findings against the research gap, the hypotheses and "
        "the closest earlier studies. Chapter 7 reports how the system was tested. Chapters 8 and 9 give the "
        "limitations, conclusions and future work.",
        align="justify",
    )


def chapter2(r: Report, D: Data) -> None:
    r.h(1, "2 Literature Review")
    r.h(2, "2.1 Post-hoc explanation methods")
    r.p(
        f"SHAP assigns each feature a contribution based on Shapley values from cooperative game theory and gives a "
        f"unified additive explanation {r.c('lundberg2017')}. For tree ensembles, TreeSHAP computes exact Shapley "
        f"values in polynomial time and aggregates them into global importance {r.c('lundberg2020')}. LIME explains a "
        f"single prediction by fitting a simple surrogate model to randomly perturbed samples around the instance "
        f"{r.c('ribeiro2016')}. Both are widely used for tabular data, and both are sensitive to the underlying model "
        f"and to collinear features {r.c('salih2024')}. Because LIME samples its neighbourhood at random, repeated "
        f"explanations of the same instance can differ; deterministic and statistical variants have been proposed to "
        f"measure or reduce this {r.c('zafar2021', 'visani2022')}. Both methods can also be manipulated to hide a "
        f"model's bias {r.c('slack2020')}.",
        align="justify",
    )
    r.h(2, "2.2 Interpretable-by-design models")
    r.p(
        f"{r.c('rudin2019', narrative=True)} argued that for high-stakes decisions, inherently interpretable models "
        "should be preferred to explaining black boxes after the fact. Generalised additive models with pairwise "
        f"interactions, implemented as Explainable Boosting Machines, can approach the accuracy of tree ensembles while "
        f"remaining transparent {r.c('lou2013', 'nori2019')}. Linear models expose their coefficients, and decision "
        "trees expose their splits, but impurity-based importance in trees is known to be biased and sensitive to small "
        f"changes in the data {r.c('strobl2007', 'breiman2001')}. Fuzzy rule-based systems express knowledge as "
        f"linguistic IF–THEN rules and are designed to handle imprecision {r.c('lu2024')}, although their "
        f"interpretability is not always discussed within mainstream interpretable machine learning "
        f"{r.c('pickering2025')}.",
        align="justify",
    )
    r.h(2, "2.3 Robustness and stability of explanations")
    r.p(
        f"{r.c('alvarez2018', narrative=True)} showed that popular explanation methods can change sharply under small "
        f"input perturbations, and {r.c('yeh2019', narrative=True)} formalised this as explanation sensitivity. "
        f"{r.c('krishna2022', narrative=True)} found that different explanation methods often disagree about the same "
        f"model, and that practitioners resolve the disagreement informally. SHAP outputs can vary between repeated runs "
        f"on the same model and instance {r.c('hwang2026')}, and SHAP and LIME explanations become less stable as "
        f"class imbalance grows {r.c('chen2023')}. Under noisy training data, SHAP rankings of Logistic Regression "
        f"degrade faster than its accuracy {r.c('yadav2026')}, and SHAP has been reported to be more stable than LIME "
        f"under noise and missing-value injection {r.c('stow2026')}. Most of this work studies inference-time "
        "perturbation, where a fixed model receives noisy inputs. This study looks instead at training-time "
        "degradation, where the model is retrained on corrupted data.",
        align="justify",
    )
    r.h(2, "2.4 Missing data and imputation")
    r.p(
        f"{r.c('rubin1976', narrative=True)} distinguished data missing completely at random (MCAR), at random given "
        "observed values (MAR) and not at random. Simple median imputation is common in practice; k-nearest-neighbour "
        f"imputation uses similar rows and often preserves structure better {r.c('troyanskaya2001')}. Both were used "
        "here, with median imputation as the main method and KNN as a sensitivity check.",
        align="justify",
    )
    r.h(2, "2.5 Closest studies and the research gap")
    rows = [
        (
            r.c("qureshi2026", narrative=True),
            "EBM and TabNet native explanations vs SHAP, LIME and Anchors on healthcare tabular data",
            "Robustness tested only by fixed input jitter, no retraining, no progressive missingness or "
            "noise in training data",
        ),
        (
            r.c("stow2026", narrative=True),
            "SHAP vs LIME under progressive noise and missing values",
            "Post-hoc methods only; no glass-box comparison",
        ),
        (
            r.c("yadav2026", narrative=True),
            "SHAP stability vs accuracy under noisy training data",
            "One model (Logistic Regression), one dataset, noise only",
        ),
        (
            r.c("stow2025", narrative=True),
            "SHAP stability under data corruption for LR, Random Forest and XGBoost",
            "One mild corruption level; SHAP only; no built-in explanations, LIME or local stability",
        ),
        (
            r.c("chen2023", narrative=True),
            "SHAP and LIME stability under progressive class imbalance",
            "Post-hoc only; imbalance rather than missingness or noise",
        ),
        (
            r.c("djauhari2026", narrative=True),
            "Intrinsic vs post-hoc explanations under retraining, temporal shift and input jitter",
            "Financial time series and deep models; no SHAP or LIME on tree ensembles; no missingness",
        ),
    ]
    r.table(
        "tab:gap",
        "Coverage of the closest existing studies",
        ["Study", "What it covers", "What it does not cover"],
        rows,
        widths=[1.6, 2.4, 2.7],
        align_right_from=None,
    )
    r.p(
        "No published study compared the built-in explanations of interpretable-by-design models with post-hoc SHAP "
        "and LIME explanations of black-box models when the training data are progressively degraded by missingness, "
        "noise and their combination, together with the resulting accuracy–stability trade-off. This is the gap the "
        "study addresses.",
        align="justify",
    )
    r.p(
        "The proposal's literature check was made on 1 November 2026. It was repeated on 22 November 2026 with an "
        "OpenAlex keyword search and a citation-graph search seeded with the six closest studies. It found three "
        f"relevant studies not covered before: {r.c('stow2025', narrative=True)}, added to Table {r.ref('tab:gap')}; "
        f"{r.c('caraker2026', narrative=True)}, who explain SHAP instability in gradient boosting; and "
        f"{r.c('masood2026', narrative=True)}, who audit explanations under distribution shift at inference time. "
        "None of them compares built-in and post-hoc explanations under training-time degradation, so the gap stands.",
        align="justify",
    )
    r.h(2, "2.6 Statistical comparison of methods")
    r.p(
        f"{r.c('demsar2006', narrative=True)} recommends the Friedman test {r.c('friedman1937')} followed by the "
        "Nemenyi post-hoc test for comparing several methods over several datasets, and the Wilcoxon signed-rank test "
        f"{r.c('wilcoxon1945')} for planned pairwise comparisons, with a correction for multiple tests such as Holm's "
        f"{r.c('holm1979')}. Kendall's W measures agreement among repeated rankings {r.c('kendall1939')}, and the "
        f"matched-pairs rank-biserial correlation gives an effect size for the Wilcoxon test {r.c('kerby2014')}. "
        "This study follows that approach.",
        align="justify",
    )


def chapter3(r: Report, D: Data) -> None:
    S, m, cfg = D.S, D.S["meta"], D.cfg
    r.h(1, "3 Methodology")
    r.h(2, "3.1 Research design")
    r.p(
        "The study is a quantitative, controlled experiment. Clean benchmark datasets were split into training and "
        "test sets; the training split was then degraded in a controlled way, every model was retrained on the "
        "degraded data, and its predictions and explanations were compared with those of the same model trained on the "
        f"clean training split of the same repeat. Figure {r.ref('fig:framework')} shows the workflow.",
        align="justify",
    )
    r.figure(
        "fig:framework",
        Path(__file__).parent / "figures" / "framework.png",
        "Experimental workflow as implemented",
        width=5.2,
    )
    r.h(2, "3.2 Datasets")
    rows = []
    for name in cfg["datasets"]:
        ds = load_benchmark(name, ROOT / "data" / "raw")
        spec = BENCHMARKS[name]
        check(len(ds.X) == m["datasets"][name], f"{name} row count")
        rows.append(
            (
                spec.title,
                f"{len(ds.X):,}",
                str(ds.X.shape[1]),
                str(len(ds.categorical)),
                spec.rule_text.replace("==", "=").replace(">=", "≥"),
                pct(ds.positive_rate * 100),
            )
        )
    r.p(
        f"Three public datasets from the UCI Machine Learning Repository were used: Breast Cancer Wisconsin "
        f"(Diagnostic) {r.c('wolberg1995')}, Heart Disease (Cleveland) {r.c('janosi1988')} and red Wine Quality "
        f"{r.c('cortez2009data', 'cortez2009')}, all under CC BY 4.0. Table {r.ref('tab:data')} gives their size after "
        "cleaning. Duplicate rows were removed and the few genuinely missing values in Heart Disease were dropped so "
        "that every baseline is fully clean. The Iris dataset was used only to debug the pipeline and is not reported.",
        align="justify",
    )
    r.table(
        "tab:data",
        "Datasets after cleaning",
        ["Dataset", "Rows", "Features", "Categorical", "Positive class", "Positive rate"],
        rows,
        widths=[2.2, 0.7, 0.8, 0.9, 1.3, 0.8],
    )
    r.h(2, "3.3 Preprocessing and leakage control")
    r.bullets(
        [
            f"Each repeat used a stratified 70/30 train–test split. The study ran {m['repeats']} repeats, each with its "
            "own split.",
            "The test set was never degraded, so changes in performance and explanations come only from the training data.",
            "Median imputation (and KNN imputation with k = 5 for the sensitivity scenario), one-hot encoding of the "
            "categorical Heart Disease features and standardisation were fitted inside a scikit-learn pipeline on the "
            "training split only.",
            "Class imbalance was handled with class weights (balanced weights, or scale_pos_weight for XGBoost) rather "
            "than resampling, because synthetic oversampling would itself change the data and the explanations. "
            "Degradation was applied after splitting, so class proportions are unchanged.",
        ]
    )
    r.h(2, "3.4 Degradation scenarios")
    rate = m["missing_rate_by_scenario"]
    rows = []
    for s in DEFAULT_SCENARIOS:
        rows.append(
            (
                sid(s.name),
                scen_label(s.name),
                pct(s.missing * 100, 0) if s.missing else "0%",
                pct(s.noise * 100, 0) if s.noise else "0%",
                pct(rate[s.name] * 100, 1),
            )
        )
    r.p(
        f"Table {r.ref('tab:scen')} lists the {len(DEFAULT_SCENARIOS)} scenarios. Missing values were removed cell by "
        "cell at the stated rate (MCAR), or, for the MAR scenario, with a probability that rises with the value of the "
        "feature most correlated with the target, the rate being corrected so the overall share matches. Noise was "
        "added as x′ = x + N(0, (k·σⱼ)²) to continuous columns only; categorical and 0/1 columns were left "
        "unchanged. Each scenario was generated afresh for every repeat with its own random seed. The last column "
        "shows the share of training cells that were actually empty, averaged over all runs.",
        align="justify",
    )
    r.table(
        "tab:scen",
        "Degradation scenarios",
        ["ID", "Scenario", "Missing", "Noise (k·SD)", "Achieved missing"],
        rows,
        widths=[0.6, 3.2, 0.8, 1.0, 1.1],
        align_right_from=2,
    )
    drivers = {BENCHMARKS[k].title: v for k, v in m["mar_drivers"].items()}
    r.p(
        "The MAR driver is chosen per split, so it can differ between repeats. Over the study the drivers were: "
        + "; ".join(f"{k}: {', '.join(v)}" for k, v in drivers.items())
        + ".",
        align="justify",
    )
    r.h(2, "3.5 Models and explanations")
    rows = []
    for c in CONFIGS:
        rows.append((c, MODEL_NAME[CONFIG_MODEL[c]], "Built-in" if c in BUILT_IN else "Post-hoc", EXPLAINS[c]))
    r.p(
        f"The black-box models were a Random Forest {r.c('breiman2001')} and XGBoost {r.c('chen2016')}. "
        f"In all, {words(len(MODELS))} models were trained, giving {words(len(CONFIGS))} model–explanation "
        f"configurations (Table {r.ref('tab:cfg')}). Every explanation was converted into a non-negative importance "
        "vector that sums to one, with one-hot columns summed back to their original feature, so rankings can be "
        "compared across explanation types. Permutation importance was also computed for every model as a common, "
        "model-agnostic cross-check. Local explanations were computed for a fixed set of "
        f"{m['n_local']} test instances per repeat (LIME with {m['lime_samples']} samples per instance). The Decision "
        "Tree has no local explanation in this design, so it has no local stability or decoupling value.",
        align="justify",
    )
    r.table(
        "tab:cfg",
        "Model–explanation configurations",
        ["Configuration", "Model", "Family", "Explanation"],
        rows,
        widths=[1.2, 2.0, 0.9, 2.6],
        align_right_from=None,
    )
    r.p(
        "A fuzzy rule-based classifier was planned subject to feasibility. It was tested and dropped: the "
        "candidate library is licensed AGPL-3.0, which is incompatible with releasing the system under the MIT "
        "licence. Chapter 8 records this as a limitation.",
        align="justify",
    )
    r.h(2, "3.6 Hyperparameter tuning")
    r.p(
        f"Each model was tuned once per dataset by {cfg['cv_folds']}-fold cross-validation (F1) on the clean training "
        "split of the first repeat, and the chosen settings were then frozen for every repeat and scenario, so "
        f"differences between scenarios cannot come from tuning. Table {r.ref('tab:tuned')} lists the chosen values.",
        align="justify",
    )
    rows = []
    for ds, models in D.tuned.items():
        for mod, v in models.items():
            params = ", ".join(f"{k} = {val}" for k, val in v["params"].items())
            rows.append((BENCHMARKS[ds].title, mod, params, f3(v["cv_f1"])))
    r.table(
        "tab:tuned",
        "Tuned hyperparameters (frozen for all scenarios)",
        ["Dataset", "Model", "Chosen values", "CV F1"],
        rows,
        widths=[2.0, 0.6, 3.2, 0.9],
        align_right_from=3,
    )
    r.h(2, "3.7 Study size and reproducibility")
    n_ds = len(m["datasets"])
    check(m["n_jobs"] == n_ds * len(m["scenarios"]) * m["repeats"], "job count")
    r.p(
        f"The full study ran {n_ds} datasets × {len(m['scenarios'])} scenarios × {m['repeats']} repeats = "
        f"{m['n_jobs']} training runs, each training all {words(len(MODELS))} models and computing every explanation. "
        "Random seeds are derived from the dataset, the scenario name and the repeat, so a run gives the same result "
        "in any order and in any process. Each finished run is cached under a fingerprint of every setting that "
        "affects its output and the engine version, so a changed setting never reuses stale results.",
        align="justify",
    )
    r.h(2, "3.8 Evaluation metrics")
    rows = [
        ("Predictive performance", "Accuracy, precision, recall, F1, balanced accuracy, ROC-AUC", "Higher is better"),
        ("Performance robustness", "Relative F1 drop Δ% = (F1₀ − F1ₛ) / F1₀ × 100", "Lower is more robust"),
        ("Global stability", "Spearman ρ between baseline and degraded importance", "1 = same ranking"),
        ("Top-feature agreement", "Jaccard similarity of the top-5 features", "1 = same top-5"),
        ("Attribution similarity", "Cosine similarity of importance vectors", "1 = same direction"),
        ("Reproducibility", "Kendall's W across repeats within a scenario", "1 = perfect agreement"),
        ("Local stability", f"Mean top-3 Jaccard over {m['n_local']} fixed test instances", "1 = same local top-3"),
        (
            "Decoupling rate",
            "Share of instances whose prediction is unchanged but whose top-1 feature changed or "
            f"top-3 Jaccard < {m['decoupling_threshold']}",
            "Lower is better",
        ),
        ("Overall robustness", "Area under the stability–degradation curve (AUDC)", "Higher is more stable"),
        ("Cost", "Training and explanation time (seconds)", "Lower is better"),
    ]
    r.table(
        "tab:metrics",
        "Evaluation metrics",
        ["Dimension", "Metric", "Interpretation"],
        rows,
        widths=[1.6, 3.6, 1.5],
        align_right_from=None,
    )
    r.p(
        "Two noise floors separate randomness from data effects. The LIME floor re-runs LIME with new seeds "
        f"({m['lime_floor_runs']} runs) on the same clean model, and the refit floor retrains each model on the same "
        "clean data with a different model seed. Data-induced change is interpreted relative to these floors "
        f"{r.c('hwang2026')}.",
        align="justify",
    )
    r.h(2, "3.9 Statistical analysis and pre-registered decision rules")
    r.p(
        "Configurations were compared with the Friedman test over dataset × scenario blocks (each block averaged over "
        "repeats), followed by the Nemenyi test and its critical difference. Planned pairwise comparisons used the "
        "two-sided Wilcoxon signed-rank test with Holm correction and the matched-pairs rank-biserial r as effect size. "
        "Means are reported with bootstrap 95% confidence intervals. The decision rule for each hypothesis was fixed in "
        "the project plan before the full study was run, and is applied exactly as written:",
        align="justify",
    )
    for h in S["hypotheses"]:
        r.bullets([[("b", f"{h['id']}. "), h["rule"]]])
    r.h(2, "3.10 Pilot study and changes before the full run")
    p1 = D.pilot_T1.set_index("cfg")["spearman"]
    t1 = D.t("T1").set_index("cfg")["spearman"]
    r.p(
        "A pilot with untuned default hyperparameters and 25 local instances was run first. Three changes followed. "
        "Hyperparameters were tuned (Section 3.6). The local sample was raised to the planned 100 instances. The "
        "decoupling rule was tightened: the pilot counted any change in the top-3 set, which flagged most instances "
        "for every configuration and could not discriminate between them, so the final rule counts a change only when "
        f"the top-1 feature changes or the top-3 Jaccard falls below {m['decoupling_threshold']}. The pilot rule is "
        "kept as a sensitivity variant. The ordering at the top was unchanged: the most stable configuration was "
        f"{p1.idxmax()} in the pilot (ρ = {f3(p1.max())}) and {t1.idxmax()} in the final study (ρ = {f3(t1.max())}).",
        align="justify",
    )
    check(p1.idxmax() == t1.idxmax(), "pilot and final top configuration agree")


def chapter4(r: Report, D: Data) -> None:
    sys.path.insert(0, str(ROOT / "backend"))
    from app.main import create_app  # noqa: PLC0415

    r.h(1, "4 System Design and Implementation")
    r.p(
        "XAI Stability Studio wraps the experiment engine in a web system so that people who do not write code can "
        "run the same stability tests on their own data. It has three layers: a Next.js front end, a FastAPI back end "
        f"and the Python experiment engine (Figure {r.ref('fig:arch')}).",
        align="justify",
    )
    r.figure(
        "fig:arch",
        Path(__file__).parent / "figures" / "architecture.png",
        "Architecture of XAI Stability Studio",
        width=5.6,
    )
    r.h(2, "4.1 Experiment engine")
    r.p(
        "The engine is a Python package, xaistab, with one module per concern: data loading, degradation, "
        "preprocessing, models, tuning, explanations, metrics, statistics, the experiment runner, the analysis that "
        "produces every table and figure, and a command-line interface. The same code runs the benchmark study and "
        "every custom run in the web system, so the two cannot drift apart. The analysis writes a summary.json file "
        "with the research-question answers, hypothesis verdicts and test statistics, plus the CSV tables and figures "
        "used in this report.",
        align="justify",
    )
    r.h(2, "4.2 Back end")
    api = create_app().openapi()
    rows = []
    for path, ops in api["paths"].items():
        for method, op in ops.items():
            rows.append((method.upper(), path, op.get("summary", "")))
    r.p(
        f"The back end is a FastAPI application with {len(rows)} endpoints (Table {r.ref('tab:api')}). Experiments run "
        "in a separate process pool so long jobs do not block the server; progress reaches the browser through "
        "server-sent events, and a run can be cancelled. Run metadata is stored in SQLite (or PostgreSQL through an "
        "environment variable) and results as files. Each finished run can be downloaded as a PDF summary or as a zip "
        "of every table, figure and JSON file. Uploads are limited in size, rows and columns, are stored under a random "
        "identifier, and are deleted with old runs after a retention period. Requests are rate-limited per client.",
        align="justify",
    )
    r.table(
        "tab:api",
        "REST API endpoints",
        ["Method", "Path", "Purpose"],
        rows,
        widths=[0.8, 2.9, 3.0],
        align_right_from=None,
        size=9,
    )
    r.h(2, "4.3 Front end")
    pages = [
        (
            "Overview",
            "The research question in plain words and the four answers from the full study, each with its key number",
        ),
        (
            "Research findings",
            "One tab per research question and one for the hypotheses: charts, answers and the "
            "statistical tests behind them",
        ),
        ("Datasets", "Choose a benchmark or upload a CSV, pick the target, and see a profile with class balance"),
        (
            "Degradation lab",
            "Sliders for missingness and noise, MCAR or MAR, KNN option, and a before/after preview "
            "with changed cells marked",
        ),
        ("Models & explainers", "Choose built-in and black-box models and the run settings"),
        ("Run experiment", "Review the setup, see the estimated run time and start the run"),
        (
            "Stability dashboard",
            "Live progress, then stability curves, the trade-off frontier, heatmap, decoupling "
            "and a baseline-vs-degraded explanation comparison",
        ),
        ("Report export", "PDF report and a zip of CSV tables and figures for each finished run"),
        ("Methods & glossary", "Plain-language definitions of every metric and test"),
    ]
    r.p(
        "The front end has the nine pages planned in the proposal (Table "
        f"{r.ref('tab:pages')}). The proposal's seven modules map onto them: the Experiment Runner is the Run page, "
        "and Explanation Comparison is part of the Stability dashboard.",
        align="justify",
    )
    r.table(
        "tab:pages",
        "Pages of XAI Stability Studio",
        ["Page", "What it does"],
        pages,
        widths=[1.6, 5.1],
        align_right_from=None,
    )
    r.p(
        "The interface follows a small design system: one accent colour, a fixed colour per configuration (so a "
        "configuration never changes colour between charts), line styles that separate built-in, SHAP and LIME "
        "results without relying on colour, light and dark themes, and responsive layouts down to phone width. Every "
        "chart has a one-sentence summary, a 'how to read this chart' note and a table view of the same numbers. The "
        "benchmark results shown in the interface are read from the same summary.json as this report, and a test "
        f"checks that they match (Chapter 7). Figures {r.ref('fig:ov')} to {r.ref('fig:dash')} show the main pages.",
        align="justify",
    )
    r.figure("fig:ov", shot("overview-light"), "Overview page", width=6.0)
    r.figure("fig:find", shot("findings-light", 0.9), "Research findings page (RQ2 tab)", width=6.0)
    r.figure(
        "fig:lab",
        shot("lab-preview"),
        "Degradation lab with the before/after preview (changed cells marked)",
        width=6.0,
    )
    r.figure(
        "fig:dash",
        shot("dashboard-light", 1.0),
        "Stability dashboard for a finished custom run",
        width=5.4,
        note="This run used a small uploaded test file and one model, so its numbers are not study results.",
    )
    r.h(2, "4.4 Technology stack")
    fe = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf8"))
    nm = ROOT / "frontend" / "node_modules"

    def npm(pkg: str) -> str:
        return json.loads((nm / pkg / "package.json").read_text(encoding="utf8"))["version"]

    rows = [
        (
            "Experiment engine",
            f"Python {platform.python_version()}; scikit-learn {md.version('scikit-learn')}, "
            f"pandas {md.version('pandas')}, NumPy {md.version('numpy')}, XGBoost {md.version('xgboost')}, InterpretML "
            f"{md.version('interpret-core')}, shap {md.version('shap')}, lime {md.version('lime')}, SciPy {md.version('scipy')}, "
            f"scikit-posthocs {md.version('scikit-posthocs')}, Matplotlib {md.version('matplotlib')}",
        ),
        (
            "Back end",
            f"FastAPI {md.version('fastapi')}, SQLAlchemy {md.version('sqlalchemy')}, ReportLab "
            f"{md.version('reportlab')}, SQLite or PostgreSQL",
        ),
        (
            "Front end",
            f"Next.js {npm('next')}, React {npm('react')}, TypeScript, Tailwind CSS {npm('tailwindcss')}, "
            f"shadcn/ui, Recharts {npm('recharts')}, TanStack Query {npm('@tanstack/react-query')}, Zod {npm('zod')}",
        ),
        (
            "Testing",
            f"pytest {md.version('pytest')}, Vitest {npm('vitest')}, Playwright {npm('@playwright/test')}, "
            f"axe-core, Lighthouse {npm('lighthouse')}",
        ),
        ("Tooling", "uv (Python workspace), npm, Ruff, mypy, ESLint, Prettier, Git"),
        ("Report", f"python-docx {md.version('python-docx')}, Microsoft Word for the table of contents"),
    ]
    check(fe["dependencies"]["next"] == npm("next"), "next version pinned")
    r.table(
        "tab:stack",
        "Technology stack with the versions used",
        ["Layer", "Technology"],
        rows,
        widths=[1.5, 5.2],
        align_right_from=None,
    )


def appendices(r: Report, D: Data) -> None:
    r.page_break()
    r.h(1, "Appendix A: User Guide")
    r.p(
        "To run XAI Stability Studio locally, install uv and Node.js, then from the repository root run make install, "
        "make api (the back end on port 8000) and, in a second terminal, npm run dev inside the frontend folder (the "
        "interface on port 3000). Then:",
        align="justify",
    )
    r.bullets(
        [
            "Open Overview for the answers from the full study, or Research findings for the charts and tests.",
            "Go to Datasets. Pick one of the three benchmarks, or upload a UTF-8 CSV with a header row (up to 5 MB, "
            "50,000 rows and 100 features). For an upload, choose the target column and which value, or which threshold, "
            "counts as positive. Rows with missing values are left out so the baseline is clean.",
            "In the Degradation lab, set the share of missing cells and the noise level, choose MCAR or MAR and the "
            "imputer, check the preview, and add the setting as a scenario. Up to eight scenarios can be added; the clean "
            "baseline is always included.",
            "In Models & explainers, choose the models and the number of repeats, local instances and LIME samples.",
            "In Run experiment, check the setup and the time estimate and start the run. The page moves to the run's "
            "dashboard, which shows live progress and can cancel the run.",
            "When the run finishes, the dashboard shows the stability curves, the trade-off chart, the heatmap, the "
            "decoupling chart and the explanation comparison. Download the PDF report or the zip from the dashboard or from "
            "Report export.",
        ],
        numbered=True,
    )
    r.p(
        "The benchmark study itself is reproduced with make study (all runs, then the analysis) and make analyze (the "
        "analysis only, from cached runs). This report is rebuilt with the commands at the top of report/build_report.py.",
        align="justify",
    )
    r.h(1, "Appendix B: Test Report")
    suites = []
    for name, label in (("engine", "Engine (pytest)"), ("backend", "Back end (pytest)")):
        root = ET.parse(Path(__file__).parent / "evidence" / f"junit_{name}.xml").getroot()
        ts = root if root.tag == "testsuite" else root.find("testsuite")
        cov = D.ev(f"coverage_{name}.json")["totals"]["percent_covered"]
        suites.append(
            (
                label,
                ts.get("tests"),
                str(int(ts.get("tests")) - int(ts.get("failures")) - int(ts.get("errors")) - int(ts.get("skipped"))),
                f1(float(ts.get("time"))),
                pct(cov),
            )
        )
    vt = D.ev("vitest.json")
    fcov = D.ev("coverage_frontend.json")["total"]["lines"]["pct"]
    dur = (max(x["endTime"] for x in vt["testResults"]) - vt["startTime"]) / 1000
    suites.append(("Front end unit (Vitest)", str(vt["numTotalTests"]), str(vt["numPassedTests"]), f1(dur), pct(fcov)))
    pw = D.ev("playwright.json")["stats"]
    suites.append(
        (
            "End-to-end and accessibility (Playwright + axe)",
            str(pw["expected"] + pw["unexpected"] + pw["flaky"]),
            str(pw["expected"]),
            f1(pw["duration"] / 1000),
            "–",
        )
    )
    r.table(
        "tab:suites",
        "Automated test suites (latest run)",
        ["Suite", "Tests", "Passed", "Time (s)", "Line coverage"],
        suites,
        widths=[3.0, 0.8, 0.8, 0.9, 1.2],
    )
    r.p("The Playwright tests are listed by name:", align="justify")
    names = []

    def walk(s: dict) -> None:
        for spec in s.get("specs", []):
            ok = all(t["status"] == "expected" for t in spec["tests"])
            names.append((spec["title"], "passed" if ok else "failed"))
        for child in s.get("suites", []):
            walk(child)

    for s in D.ev("playwright.json")["suites"]:
        walk(s)
    r.table("tab:e2e", "End-to-end and accessibility tests", ["Test", "Result"], names, widths=[5.5, 1.2], size=9)
    r.h(1, "Appendix C: Study Configuration")
    r.p("The full study was run with study/config.yaml:", align="justify")
    for k, v in D.cfg.items():
        r.p(f"{k}: {v}", size=10, after=0)
    r.p("")
    r.p(
        "Scenarios S0 to S11 are defined in the engine (Table "
        f"{r.ref('tab:scen')}); tuned hyperparameters are in Table {r.ref('tab:tuned')}.",
        align="justify",
    )


def appendix_usability(r: Report) -> None:
    r.h(1, "Appendix D: Usability Test Materials")
    r.p(
        "The full protocol, consent statement and recording template are in docs/usability/README.md. Participants "
        "use a synthetic file, docs/usability/sample_patients.csv, so no real personal data is involved. Each task is "
        "marked as completed without help or not.",
        align="justify",
    )
    r.bullets(
        [
            "Find which explanation method stayed most stable in the study.",
            "Upload sample_patients.csv and set diabetic = yes as the positive class.",
            "Remove 20% of the training values, look at the preview and add it as a scenario.",
            "Choose Logistic Regression and Random Forest with one repeat and start the run.",
            "When the run has finished, download the PDF report.",
        ],
        numbered=True,
    )
    r.p(
        "After the tasks, each participant rates the ten SUS statements from 1 (strongly disagree) to 5 (strongly agree):"
    )
    r.bullets(
        [
            "I think that I would like to use this system frequently.",
            "I found the system unnecessarily complex.",
            "I thought the system was easy to use.",
            "I think that I would need the support of a technical person to be able to use this system.",
            "I found the various functions in this system were well integrated.",
            "I thought there was too much inconsistency in this system.",
            "I would imagine that most people would learn to use this system very quickly.",
            "I found the system very cumbersome to use.",
            "I felt very confident using the system.",
            "I needed to learn a lot of things before I could get going with this system.",
        ],
        numbered=True,
    )


# ---------------------------------------------------------------- assemble


def build(numbers: dict[str, int], D: Data) -> Report:
    r = Report(numbers=numbers, refs=D.refs)
    cover(r)
    abstract(r, D)
    acknowledgements(r)
    front_lists(r)
    for ch in (chapter1, chapter2, chapter3, chapter4, chapter5, chapter6, chapter7):
        r.page_break()
        ch(r, D)
    from results import chapter8, chapter9  # noqa: PLC0415

    for ch in (chapter8, chapter9):
        r.page_break()
        ch(r, D)
    r.page_break()
    r.h(1, "References")
    r.references()  # appendices cite nothing, so the list is complete here
    appendices(r, D)
    appendix_usability(r)
    return r


def main() -> None:
    D = Data()
    first = build({}, D)
    final = build({**first.made}, D)
    check(final.made == first.made, "numbering stable between passes")
    unused = sorted(set(D.refs) - set(final.cited))
    if unused:
        print("not cited (left out of the reference list):", ", ".join(unused))
    final.doc.save(OUT)
    print(
        f"wrote {OUT} ({final.counter['Table']} tables, {final.counter['Figure']} figures, "
        f"{len(final.cited)} references)"
    )


if __name__ == "__main__":
    main()
