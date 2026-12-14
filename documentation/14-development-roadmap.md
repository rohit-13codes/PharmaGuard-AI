# 14 — Development Roadmap & Governance Plan

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-14
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14
- **Estimated Timeline:** ~12–16 weeks (consistent part-time execution, controlled scope)

---

## 1. Complete 12-Phase Roadmap (Phases 0–11)

| Phase | Workstream | Primary Deliverable / Exit Condition | Milestone |
| :---: | :--- | :--- | :---: |
| **0** | **Requirements & Documentation** | Finalized ADRs (§6.4) + 15 baselined Phase 0 docs (Appendix A). | M1 |
| **1** | **Environment & Repository** | Independent `PharmaGuard AI` repo layout (§15), `.venv`, Node setup, CI baseline, `/health` & `/ready` app. | **M1** |
| **2** | **Data Acquisition** | Versioned dataset catalogue + working P0 ingestion adapters (`openFDA`, `RxNorm`, `PubMed`, `SIDER`). | M2 |
| **3** | **Database & ETL** | Alembic migrations, normalized PostgreSQL + `pgvector` schema, DQ gates & idempotent loading. | **M2** |
| **4** | **Backend Foundation** | Argon2id auth, RBAC, core API contracts (`/api/v1`), audit logging, error envelope. | M3 |
| **5** | **Pharmacovigilance** | Searchable AE reports, reaction analysis, independently tested `PRR`/`ROR` calculations & exports. | **M3** |
| **6** | **Clinical Research** | `PubMed` / `PMC OA` & `ClinicalTrials.gov` search with traceable source metadata. | **M4** |
| **7** | **Biomedical NLP** | Evaluated NER & relation extraction pipeline + model card + human-review workflow. | M5 |
| **8** | **Drug Intelligence** | Source-backed interaction evidence & PostgreSQL Knowledge Graph exploration. | M5 |
| **9** | **AI Research Assistant** | Document upload, chunking, `pgvector` hybrid retrieval, cited answers & abstention tests. | **M5** |
| **10** | **Frontend Integration** | Complete 12-page React/TypeScript/Plotly researcher & admin UI with all UX safeguards. | M6 |
| **11** | **Testing & Deployment** | Full E2E, security, performance tests, backup/restore drill, Docker Compose & user/ops docs. | **M6** |

---

## 2. Major Milestones

- **M1 — Foundation:** Requirements, architecture, repository, and dev environment approved (Phases 0–1).
- **M2 — Data Foundation:** Core P0 sources ingested, versioned, normalized, and validated (Phases 2–3).
- **M3 — Safety Engine:** Auth/RBAC + reproducible safety report analysis & verified PRR/ROR signals (Phases 4–5).
- **M4 — Research Intelligence:** Publication & clinical-trial workflows operational (Phase 6).
- **M5 — AI Capabilities:** NLP, Drug Interactions/KG, and RAG validated to documented thresholds (Phases 7–9).
- **M6 — Release:** Integrated platform tested, containerized, documented, and release-ready (Phases 10–11).

---

## 3. Initial Release Vertical Slice Priority (§19.1)

Before expanding into P1/P2 modules, Phases 1–5 (+ early UI slice) prioritize delivering a complete end-to-end pharmacovigilance slice:
- Login + RBAC
- RxNorm medicine search & normalization
- Reproducible small `openFDA`/`FAERS` pipeline into `Validated`
- Descriptive safety dashboard + verified `ROR`/`PRR` signal calculation
- Dataset Manager + exportable analysis summary + automated tests & docs

---

## 4. Key Risks & Mitigations (§17)

| Risk | Mitigation |
| :--- | :--- |
| External API/schema changes | Versioned adapters, contract fixtures, schema validation gates |
| License restrictions (`PMC`, `SIDER`, `RxNorm`) | Verify terms prior to download; store license & attribution per source |
| FAERS duplicate/bias misinterpretation | Version deduplication + mandatory caveats on every screen & export |
| Limited laptop memory/VRAM (12 GB / 4 GB) | Streaming ETL, small sample cohorts, CPU baselines, compact embeddings |
| Hallucinated RAG answers | Chunk/page citation resolver + strict abstention on weak evidence |
| Scope creep | Strict phase gates; defer Neo4j, Celery/Redis, P2 sources unless justified |

---

## 5. Governance & Development Cycle (§18)

Every implementation task follows this 10-step cycle:
1. Define small milestone & acceptance criteria → 2. Review relevant Phase 0 spec → 3. Plan file-level changes → 4. Implement one vertical slice → 5. Run unit & integration tests → 6. Review security, provenance & error handling → 7. Update docs/examples → 8. Commit checkpoint to Git → 9. Demonstrate with reproducible test data → 10. Record known limitations & next actions.

**AI-Assisted Development Rules (§18.3):** All generated code must be reviewed and tested; never paste secrets or private data into external tools; never accept generated medical claims without source verification.
