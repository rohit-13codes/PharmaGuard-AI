# 01 — Software Requirements Specification (SRS)

- **Project:** PharmaGuard AI — Pharmaceutical Safety & Clinical Intelligence Platform
- **Document ID:** PG-DOC-01
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14
- **Owner:** Engineering & Research Team

---

## 1. Purpose and Intended Use

PharmaGuard AI is an independent, research-oriented pharmaceutical safety and clinical intelligence platform (with zero runtime or code dependency on PIAP or PeerLink). It unifies public and explicitly authorized drug-safety reports, standardized drug terminologies, biomedical literature, clinical-trial registries, documented interaction evidence, and source-grounded document QA into a single traceable research workspace.

### Intended Use Statement
- **Primary Purpose:** Research, exploratory pharmacovigilance analytics, biomedical evidence retrieval, and educational/technical demonstration.
- **Explicit Exclusion:** PharmaGuard AI is **not** a medical device, diagnostic tool, prescribing system, or validated regulatory pharmacovigilance submission platform. It must never recommend starting, stopping, or changing any medication, nor substitute for qualified clinical judgment.

---

## 2. Stakeholders and User Roles

| Role | Description | Key Permissions |
| :--- | :--- | :--- |
| **Administrator** | System & governance operator | Manage users, roles, system configuration, data-source settings, pipeline triggers, and audit log review. |
| **Researcher** | Primary scientific user | Search medicines, inspect normalized identities, explore safety analytics & signals, search literature/trials, review interactions/knowledge graph, upload authorized docs, query AI Research Assistant, and export reports. |
| **Analyst** | Quantitative safety analyst | Run approved statistical/disproportionality analyses, inspect validated datasets and visualizations, and export permitted analytical summaries. |
| **Viewer** | Read-only stakeholder | View authorized dashboards, summaries, and shared reports; cannot modify data, upload documents, or run admin/write actions. |

---

## 3. Scope and Boundaries

### 3.1 In Scope (Full Blueprint & Vertical Slice)
1. Public/authorized data ingestion from `openFDA Drug Event API`, `FDA FAERS quarterly files`, `SIDER`, `RxNorm`, `PubMed`, `PMC Open Access`, `ClinicalTrials.gov`, `PubChem`, `ChEMBL`, and `India PvPI` public guidance.
2. Four-zone data pipeline (`Raw → Processed → Validated → Derived`) with immutable raw storage and full lineage.
3. Drug and reaction terminology normalization (preserving original source strings alongside normalized IDs).
4. Descriptive safety analytics and transparent disproportionality calculations (`PRR`, `ROR` with confidence intervals, denominators, and caveats).
5. Biomedical publication and clinical-trial search, metadata extraction, and citation export.
6. Documented drug-interaction exploration kept strictly separate from unvalidated NLP candidate extractions.
7. Evaluated biomedical NLP experiments (NER and relation extraction) with human-review workflows.
8. Authorized document ingestion and passage-cited RAG question answering (`pgvector`).
9. Role-aware research dashboards, audit logging, and reproducible Docker-ready deployment.

### 3.2 Out of Scope / Non-Goals (Initial Release)
- Patient-specific diagnosis, treatment selection, prescribing, or clinical alerts.
- Automated recommendations to start, stop, or alter therapy.
- Claims that FAERS/openFDA counts establish incidence, prevalence, or causality.
- Unapproved access to restricted regulatory, hospital, or patient-identifiable databases.
- Large-scale fine-tuning of biomedical language models or full mirroring of unrestricted archives.
- Multi-region microservices deployment.

### 3.3 First-Release Vertical Slice Scope (§19.1)
The initial usable release delivers an end-to-end pharmacovigilance vertical slice:
- Independent login and RBAC enforcement.
- Drug search and normalization via RxNorm mappings.
- Small, reproducible `openFDA`/`FAERS` ingestion pipeline into `Raw → Processed → Validated`.
- Validated report and reaction records with full source traceability.
- Descriptive safety dashboard displaying denominators, missingness, and limitations.
- At least one independently verified disproportionality method (`ROR` and/or `PRR`).
- Research source links and exportable analysis summaries (preserving methodology/provenance).
- Dataset manager showing source versions, ingestion status, and quality-check results.
- Automated tests, setup instructions, and operational documentation.

---

## 4. Core Use Cases

| ID | Use Case | Primary Actor(s) | Priority |
| :--- | :--- | :--- | :--- |
| **UC-01** | Search a medicine by generic name, brand name, or standardized identifier | Researcher, Analyst, Viewer | P0 |
| **UC-02** | Review normalized medicine identity, ingredients, and source mappings | Researcher, Analyst | P0 |
| **UC-03** | Inspect adverse-event reports and reaction patterns with filters (time, attributes, source) | Researcher, Analyst | P0 |
| **UC-04** | Review potential statistical safety signal (formula, numerator, denominator, threshold, uncertainty) | Researcher, Analyst | P0 |
| **UC-05** | Search biomedical publications and clinical trials related to a medicine or condition | Researcher | P1 |
| **UC-06** | Inspect source-backed evidence for a documented interaction between two medicines | Researcher, Analyst | P1 |
| **UC-07** | Upload an authorized research document and ask questions with page/passage-level citations | Researcher | P1 |
| **UC-08** | Explore medicine–event–publication–trial relationships in a knowledge graph view | Researcher, Analyst | P1 |
| **UC-09** | Export a reproducible research summary (with source, retrieval date, settings, and caveats) | Researcher, Analyst | P0 |
| **UC-10** | Manage users, roles, source ingestion schedules/runs, and inspect security audit logs | Administrator | P0 |

---

## 5. Functional Requirements

### 5.1 Pharmacovigilance Intelligence (`MOD-PV`)
- **FR-PV-01:** Ingest `openFDA` drug-event API records and selected `FAERS` quarterly files with pagination, rate-limit handling, retries, and checksum logging.
- **FR-PV-02:** Parse report metadata, drugs (role, name), reactions, outcomes, and therapy dates while preserving source IDs, report versions, and follow-up relationships.
- **FR-PV-03:** Normalize medicine concepts (`RxNorm`) and reaction terminology where mappings exist, retaining original raw strings.
- **FR-PV-04:** Filter reports by medicine, reaction, date range, report attributes, and outcome.
- **FR-PV-05:** Compute and expose `PRR` and `ROR` (with 95% CI, 2×2 contingency counts, denominator definitions, and configurable thresholds).
- **FR-PV-06:** Display explicit safety caveats alongside all counts and signals (under-reporting, duplicate/follow-up bias, confounding, no causality/incidence claims).
- **FR-PV-07:** Export reproducible analysis summaries (CSV/JSON/PDF-ready report metadata).

### 5.2 Clinical Research Intelligence (`MOD-CR`)
- **FR-CR-01:** Query `PubMed` via NCBI E-utilities for bibliographic metadata and permitted abstracts.
- **FR-CR-02:** Retrieve full text strictly from appropriately licensed `PMC Open Access` content, retaining license metadata.
- **FR-CR-03:** Query `ClinicalTrials.gov` API v2 for study records, interventions, conditions, status, and posted results.
- **FR-CR-04:** Support filtering, saved queries, citation export, and clear visual distinction between registered protocols, posted results, and peer-reviewed publications.

### 5.3 Drug Interaction Intelligence (`MOD-DI`)
- **FR-DI-01:** Normalize selected drug concepts and active ingredients.
- **FR-DI-01a:** Ingest interaction/side-effect reference records (`SIDER` and explicitly licensed sources) with attribution and version tracking.
- **FR-DI-02:** Store provenance, source version, interaction classification, evidence text, limitations, and review status.
- **FR-DI-03:** Provide pairwise medicine search and graph exploration.
- **FR-DI-04:** Enforce strict separation in storage and UI between curated interaction evidence and unvalidated NLP-extracted candidate relationships.

### 5.4 Biomedical NLP Engine (`MOD-NLP`)
- **FR-NLP-01:** Preprocess abstracts and authorized full-text documents cleanly.
- **FR-NLP-02:** Run evaluated NER for medicines, conditions, adverse events, and selected biomedical entity types.
- **FR-NLP-03:** Normalize extracted entities to controlled identifiers where possible.
- **FR-NLP-04:** Run baseline and model-based relation extraction, storing model version, confidence, character span, and source document ID.
- **FR-NLP-05:** Provide human-review status workflows (`candidate`, `approved`, `rejected`) and display precision/recall/F1 evaluation metrics and limitations.

### 5.5 AI Research Assistant & RAG (`MOD-RAG`)
- **FR-RAG-01:** Accept only authorized PDF/text uploads within configured MIME type and size limits; treat uploaded content as untrusted data.
- **FR-RAG-02:** Extract text and metadata while preserving page numbers and source document IDs.
- **FR-RAG-03:** Chunk text with context/heading preservation and index embeddings in PostgreSQL (`pgvector`).
- **FR-RAG-04:** Retrieve (semantic + keyword) and optionally rerank passages, filtered by user/role document access permissions.
- **FR-RAG-05:** Generate evidence-constrained answers where every claim resolves to an ingested passage/page citation; return an explicit insufficient-evidence abstention response when sources do not support an answer.
- **FR-RAG-06:** Label all answers as AI-generated research assistance, never clinical advice.

### 5.6 Pharmaceutical Analytics & Admin (`MOD-ANL`, `MOD-ADM`)
- **FR-ANL-01:** Provide dashboards for ingestion status, data freshness, adverse-event/reaction distributions, time trends, research summaries, and relationship graphs.
- **FR-ANL-02:** Require every chart and metric to display unit, denominator, time range, data source, and limitations.
- **FR-ADM-01:** Provide user management, RBAC role assignment, dataset catalogue inspection, pipeline run history, and security audit log viewing.

---

## 6. Non-Functional Requirements

- **NFR-01 (Security):** Argon2id password hashing, HTTP-only/secure token or session handling, server-side RBAC on every endpoint, parameterized SQL only, rate limiting on auth/public endpoints, secrets outside source control.
- **NFR-02 (Privacy):** No direct patient identifiers in initial release; strict tenant/user isolation for private uploaded RAG documents.
- **NFR-03 (Reproducibility & Provenance):** Every pipeline and analysis run records source version, retrieval timestamp, checksum, code/model version, and parameters (`pipeline_runs`, `analysis_runs`).
- **NFR-04 (Hardware Efficiency):** Local development and baseline workloads must run reliably within **Windows 11, Intel Core i5-12450HX, 12 GB RAM, NVIDIA RTX 2050 (4 GB VRAM)** using streaming/chunked ETL and lightweight models.
- **NFR-05 (Reliability & Idempotency):** Ingestion pipelines must be resumable and idempotent without duplicating records on retry.
- **NFR-06 (Accessibility & UX):** Responsive React UI with clear loading, empty, error, and partial-data states and explicit confirmation for destructive actions.

---

## 7. Acceptance Criteria Summary

Phase completion and release acceptance require verifiable evidence across all 11 areas defined in Blueprint §14: Data Ingestion, Data Quality, Drug Normalization, Pharmacovigilance, Clinical Research, NLP, RAG, Security, Frontend, Deployment, and Documentation. No feature is complete without backend validation, tests, provenance tracking, error handling, and updated docs.
