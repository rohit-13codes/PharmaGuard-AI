# 06 — Machine Learning & Statistical Signal Specification

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-06
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14

---

## 1. Task-First Model & Method Selection (§10.1)

| Task | Initial Baseline | Advanced Candidate (If Justified) | Primary Evaluation Metrics |
| :--- | :--- | :--- | :--- |
| **Safety signal detection** | `PRR` and `ROR` with 95% CI & count guards | Information Component (IC) / Bayesian shrinkage (future) | Exact formula verification against hand-calculated 2×2 fixtures, reproducibility, sensitivity |
| **Drug normalization** | Exact + normalized string match via `RxNorm` API/tables | Reviewed fuzzy matching + synonym table | Top-1 / Top-k accuracy, unresolved rate |
| **Text classification** | TF-IDF + Logistic Regression | Fine-tuned compact transformer (only if baseline insufficient) | Macro-F1, per-class F1, PR-AUC |
| **Biomedical NER** | `scispaCy` / rule-assisted baseline | `BioBERT` / `PubMedBERT` inference | Precision, Recall, F1 by entity type & span |
| **Relation extraction** | Rule/dependency baseline | Biomedical relation model | Precision, Recall, F1 on annotated relations |
| **Semantic retrieval** | `BAAI/bge-small-en-v1.5` (384d) + PostgreSQL FTS | Biomedical dense embedder + cross-encoder reranker | Recall@k, MRR, nDCG on judged queries |

---

## 2. Disproportionality Mathematical Specification (`PRR` & `ROR`)

Calculations operate strictly on **Validated, deduplicated (`is_latest_version = TRUE`)** reports within a defined denominator population (source, date range, and filters recorded on `analysis_runs`).

### 2.1 2×2 Contingency Table
For a target medicine $X$ and target adverse event $Y$:
- $a$: Reports containing both $X$ and $Y$
- $b$: Reports containing $X$ without $Y$
- $c$: Reports containing $Y$ without $X$
- $d$: Reports containing neither $X$ nor $Y$
- $N = a + b + c + d$ (total deduplicated reports in the selected denominator)

### 2.2 Proportional Reporting Ratio (PRR)
$$\text{PRR} = \frac{a / (a + b)}{c / (c + d)}$$
$$\text{SE}(\ln \text{PRR}) = \sqrt{\frac{1}{a} - \frac{1}{a + b} + \frac{1}{c} - \frac{1}{c + d}}$$
$$95\%\text{ CI} = \exp\left(\ln(\text{PRR}) \pm 1.96 \cdot \text{SE}(\ln \text{PRR})\right)$$

### 2.3 Reporting Odds Ratio (ROR)
$$\text{ROR} = \frac{a / b}{c / d} = \frac{a \cdot d}{b \cdot c}$$
$$\text{SE}(\ln \text{ROR}) = \sqrt{\frac{1}{a} + \frac{1}{b} + \frac{1}{c} + \frac{1}{d}}$$
$$95\%\text{ CI} = \exp\left(\ln(\text{ROR}) \pm 1.96 \cdot \text{SE}(\ln \text{ROR})\right)$$

### 2.4 Edge-Case Guards & Default Thresholds
- **Minimum count threshold:** Default $a \ge 3$ (configurable per `analysis_run`); pairs below minimum count are marked `threshold_met = FALSE` with an explicit low-count note.
- **Zero-cell guard:** If $b = 0$, $c = 0$, or $d = 0$, standard unadjusted ratio/log-SE is undefined — return `null` estimate with `zero_cell_guard` note (or optional documented +0.5 Haldane–Anscombe continuity flag if explicitly enabled in run parameters, never silently applied).
- **Default signal screen heuristic (configurable):** e.g., $a \ge 3$, lower 95% CI $> 1.0$, and $\text{PRR} \ge 2.0$ (with $\chi^2$ optional supplemental statistic).
- **Mandatory Limitation Banner:** Every output carries: *"Disproportionality metrics detect statistical reporting associations in spontaneous reports; they do not establish causality, incidence, or comparative drug safety."*

---

## 3. Nine-Step Model Lifecycle (§10.2)

1. Define intended task, user persona, and acceptable error profile.
2. Select dataset with documented license and annotation provenance.
3. Create or adopt a task-specific annotation guide.
4. Split data (`train`/`val`/`test`) **grouped by document, report, or entity** to prevent data leakage.
5. Build and benchmark simple baselines before any transformer model.
6. Train/configure with deterministic seeds, logging code, data, and model versions.
7. Evaluate on held-out test set with subgroup and error analysis.
8. Write a **Model Card** documenting intended use, limitations, and prohibited clinical interpretations.
9. Deploy behind versioned APIs with drift/failure monitoring.

---

## 4. Hardware-Aware Execution Strategy (§10.3)

- **Verified Target Machine:** Windows 11, Intel Core i5-12450HX, **NVIDIA GeForce RTX 2050 (4096 MiB VRAM)**, **12 GB system RAM**, **Python 3.13.17**.
- **Rules:**
  - Prefer CPU-friendly baselines (`scikit-learn`, `RxNorm` lookup, statistical SQL/NumPy) for P0/Release 1.
  - Keep transformer inference batch sizes small (`batch_size = 8` or `16`, FP16/mixed precision where supported) and unload models when idle to respect 4 GB VRAM.
  - Never attempt full pretraining or multi-billion-parameter fine-tuning locally; use small evaluated models or external cloud GPU only if explicitly approved later.
