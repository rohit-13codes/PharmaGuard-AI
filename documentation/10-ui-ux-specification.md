# 10 — UI / UX Specification

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-10
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14
- **Frontend Stack:** React, TypeScript, Tailwind CSS, Plotly

---

## 1. Information Architecture (12 Pages, §12)

| # | Page | Route | Primary Purpose | Accessible Roles |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Overview** | `/` | Project dashboard, recent activity, ingestion health & quick search | All |
| 2 | **Drug Explorer** | `/drugs` | Search normalized medicines & inspect RxNorm/external mappings | All |
| 3 | **Safety Intelligence** | `/safety` | Explore adverse-event reports, reaction patterns & trends | All |
| 4 | **Signal Detection** | `/signals` | Inspect & compute PRR/ROR signals with 2×2 counts & caveats | All (compute: Analyst+) |
| 5 | **Clinical Research** | `/research` | Search PubMed publications & ClinicalTrials.gov records | All |
| 6 | **Drug Interactions** | `/interactions` | Review curated interaction evidence (separate from NLP candidates) | All |
| 7 | **Biomedical NLP** | `/nlp` | Inspect NER/relation extractions, review queue & model evals | All (review: Researcher+) |
| 8 | **AI Research Assistant** | `/assistant` | Upload authorized docs & ask passage-cited RAG questions | Researcher, Analyst, Admin |
| 9 | **Knowledge Graph** | `/graph` | Interactive medicine–event–publication–trial graph & provenance | All |
| 10 | **Analytics** | `/analytics` | Descriptive distributions, drill-downs & reproducible exports | All (export: Analyst+) |
| 11 | **Dataset Manager** | `/datasets` | Inspect source versions, licenses, pipeline runs & DQ checks | All (trigger: Admin) |
| 12 | **Administration** | `/admin` | Manage users, roles, system configuration & security audit logs | Administrator only |

---

## 2. Core UX & Visual Standards (§12.1)

1. **Responsive Layout & Accessible Navigation:**
   - Persistent collapsible sidebar + top context/status bar; keyboard navigable (`Tab`, focus rings, ARIA labels on controls and charts).
   - Clear active-route indication and role-aware navigation (hide/disable Admin routes for non-admins; server always enforces RBAC).
2. **Design Tokens, Default Light Theme & Component States:**
   - **Default Theme:** Clean, high-contrast **light theme** by default (`slate-50` canvas, `white` cards, dark slate text) for extended scientific reading, paired with an optional **Dark Mode toggle** in the header persisted in `localStorage`.
   - Consistent typography, spacing scale, and semantic color tokens (e.g., distinct visual badges for `Curated Evidence`, `Statistical Signal`, `NLP Candidate`, `AI-Generated Summary`).
   - Every data view implements **4 explicit UI states**: `Loading` (skeletons), `Empty` (guidance on next action), `Partial Data` (warning banner with missingness info), and `Error` (actionable message + retry).
3. **Context-Preserving Filters & Drill-Downs:**
   - URL query parameters sync selected filters (`medicine_id`, `date_from`, `date_to`, `source`) so sharing/refreshing preserves context and drill-downs from charts to underlying reports work seamlessly.
4. **Mandatory Attribution & Caveat Placement:**
   - Every table, chart, and signal panel shows: **Data Source**, **Source Version / Retrieval Date**, **Denominator ($N$)**, **Time Range**, and **Limitations Banner**.
   - **Safety Intelligence / Signal Detection Banner:** *"Spontaneous reports reflect reporting patterns, not causality, incidence, or comparative safety."*
   - **AI Assistant Banner:** *"AI-generated research summary grounded only in uploaded/authorized sources. Not medical advice."*
5. **Accessible Charts (Plotly):**
   - Explicit axis units, non-truncated informative labels, colorblind-safe palettes, hover tooltips showing exact counts (`a, b, c, d`, CI bounds), and tabular data fallback.
6. **Destructive Action Safeguards:**
   - Deleting documents, revoking users, or triggering full dataset reloads require explicit confirmation dialogs.
7. **Reproducible Exports:**
   - Exported CSV/JSON summaries include a metadata header/block containing query filters, source versions, retrieval timestamp, `analysis_run_id`, and caveats.

---

## 3. Core User Journeys (E2E Targets)

1. **Researcher Vertical Slice:** Login → Search medicine (`Drug Explorer`) → View normalized `RxCUI` & ingredients → Drill into `Safety Intelligence` → Inspect `Signal Detection` PRR/ROR + 2×2 counts → Export summary.
2. **Evidence & RAG Journey:** Upload authorized PDF (`AI Research Assistant`) → Wait for ingestion status `ready` → Ask research question → Click passage citation to verify page text → Verify abstention on out-of-scope question.
3. **Administrator Journey:** Login → Create Analyst account (`Administration`) → Trigger P0 ingestion check (`Dataset Manager`) → Inspect `pipeline_runs` counts and `audit_logs`.
