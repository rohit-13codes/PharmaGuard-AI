# 12 — Testing and QA Plan

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-12
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14

---

## 1. Definition of Done (§19.3)

A feature or phase deliverable is **only complete** when all of the following are present and passing:
1. Working backend/pipeline implementation and frontend integration (where applicable).
2. Automated unit/integration tests passing with no skipped assertions.
3. Explicit error handling and server-side RBAC enforcement.
4. Complete source provenance and safety caveats preserved.
5. Updated documentation and reproducible run instructions.

---

## 2. Acceptance Evidence Matrix (§14)

| Area | Required Acceptance Evidence |
| :--- | :--- |
| **Data Ingestion** | Repeatable P0 ingestion run with retries, pagination, raw retention, SHA-256 checksums, and zone count reconciliation. |
| **Data Quality** | Documented schema checks, missingness report, duplicate/follow-up version handling, and lineage verification. |
| **Drug Normalization** | Measured `RxNorm` mapping coverage, logged unresolved cases, and human-reviewed accuracy sample. |
| **Pharmacovigilance** | Independent hand-calculated `PRR`/`ROR` fixture tests matching code output to tolerance (`1e-6`), plus explicit caveat banners. |
| **Clinical Research** | Accurate `PMID`, `PMCID`, `NCT ID`, dates, URLs, and protocol-vs-results distinction. |
| **Biomedical NLP** | Held-out grouped split Precision, Recall, F1, and error taxonomy report per task/model version. |
| **RAG Assistant** | Citation resolution tests (100% real chunk/page mapping), retrieval metrics (`Recall@k`/`MRR`), faithfulness, and abstention tests on unanswerable queries. |
| **Security** | Auth/RBAC boundary tests (401/403), SQLi/XSS input checks, upload validation tests, secret-scan pass, and audit log verification. |
| **Frontend** | Vitest component tests + Playwright E2E journeys (researcher & admin) + keyboard/accessibility & error/empty-state checks. |
| **Deployment** | Reproducible build, `.env` config check, `/health` & `/ready` pass, and backup/restore drill evidence. |
| **Documentation** | Up-to-date setup, API, data, model, operations, and user guides. |

---

## 3. Nine-Level Testing Strategy (§14.1)

| Level | Tooling | Scope |
| :--- | :--- | :--- |
| **1. Unit Tests** | `pytest`, `vitest` | Parsers, drug normalization logic, PRR/ROR math, chunkers, Pydantic validators, React UI components. |
| **2. Contract Tests** | `pytest` + recorded JSON fixtures | External API adapters (`openFDA`, `RxNorm`, `PubMed`, `ClinicalTrials.gov`) and FastAPI OpenAPI response schemas. |
| **3. Integration Tests** | `pytest` + test PostgreSQL/`pgvector` | End-to-end DB migrations, ETL upsert idempotency, RBAC API routes, `pgvector` hybrid retrieval. |
| **4. Statistical Verification** | `pytest` | Hand-calculated 2×2 contingency tables, zero-cell guards, 95% CI formulas, and edge cases. |
| **5. ML Evaluation** | Evaluation scripts (`machine_learning/evaluation/`) | Held-out, leak-free grouped evaluation for NER, RE, and normalization. |
| **6. RAG Evaluation** | Curated QA + gold-passage fixture suite | Retrieval Recall@k/MRR, citation resolution accuracy, prompt-injection resistance, abstention rate. |
| **7. End-to-End (E2E)** | `Playwright` | Full Researcher and Administrator journeys across UI + API + DB. |
| **8. Security Tests** | `pytest` + `pip-audit` + `npm audit` | RBAC bypass attempts, cross-user RAG document access denial, invalid file upload rejection, dependency CVEs. |
| **9. Performance Tests** | Timed local benchmark scripts | Ingestion throughput, signal query latency, and RAG query latency on **i5-12450HX / RTX 2050 4GB / 12GB RAM**. |
