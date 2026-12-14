# 02 — Software Architecture Document (SAD)

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-02
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14

---

## 1. Architectural Overview

PharmaGuard AI follows a **Modular Monolith** architecture:
- One deployable **FastAPI** backend organized into strongly bounded domain modules (`pharmacovigilance`, `clinical_research`, `drug_intelligence`, `nlp`, `rag`, `analytics`, `admin`).
- One **React + TypeScript** single-page frontend communicating via typed REST/JSON contracts (`/api/v1`).
- One primary relational + vector database (**PostgreSQL + `pgvector`**).
- Independently testable `data_engineering/`, `machine_learning/`, `rag_engine/`, and `knowledge_graph/` Python packages sharing clean domain interfaces.

This avoids premature microservices overhead on single-node/local hardware while keeping clear module boundaries for future extraction if scale requires it.

---

## 2. System Context & Layer Architecture

```text
+-------------------------------------------------------------------+
|                        Presentation Layer                         |
|      React + TypeScript + Tailwind CSS + Plotly (12 Pages)        |
+---------------------------------+---------------------------------+
                                  | HTTPS / Typed REST JSON (/api/v1)
+---------------------------------v---------------------------------+
|                      API & Application Layer                      |
|   FastAPI | Pydantic v2 | Auth/RBAC Middleware | Audit Logger     |
+---------------------------------+---------------------------------+
                                  |
+---------------------------------v---------------------------------+
|                          Domain Modules                           |
|  Pharmacovigilance | Clinical Research | Drug Interactions        |
|  Biomedical NLP    | AI RAG Assistant  | Analytics | Datasets     |
+--------+------------------------+------------------------+--------+
         |                        |                        |
+--------v--------+      +--------v--------+      +--------v--------+
|  Data Services  |      |   Processing    |      |  Raw / Object   |
| PostgreSQL 16+  |      | Pandas / NumPy  |      | Storage Adapter |
|   + pgvector    |      | PyTorch / NLP   |      | (Local / S3)    |
+-----------------+      +-----------------+      +-----------------+
```

### Layer Responsibilities
1. **Presentation:** Dashboards, medicine search, safety signal explorer, literature/trial search, document upload & cited RAG chat, graph visualization, dataset manager, and admin UI.
2. **API / Application:** Request validation (Pydantic), JWT/session auth, server-side RBAC enforcement, rate limiting, structured error responses, and audit trail recording.
3. **Domain Modules:** Business rules, disproportionality math (`PRR`/`ROR`), provenance enforcement, RAG citation verification, and safety caveat injection.
4. **Data Services:** PostgreSQL transactional tables, `pgvector` similarity search, and relational graph queries.
5. **Processing & Pipelines:** Idempotent ingestion adapters, schema validators, RxNorm normalization, NLP inference, and chunking/embedding jobs.
6. **Operations:** Docker Compose, GitHub Actions CI, database migrations (Alembic), structured logging, and backup/restore scripts.

---

## 3. Logical Data Flow

1. **Acquire:** Source adapters fetch API pages or bulk files (`openFDA`, `RxNorm`, `PubMed`, `SIDER`, etc.) with retry/rate-limit controls and compute SHA-256 checksums.
2. **Stage Raw:** Original payloads are written unchanged to immutable raw storage (`datasets/raw/<source>/<version>/`) and registered in `pipeline_runs` / `evidence_sources`.
3. **Process & Normalize:** Parsers validate required fields, deduplicate/track follow-up report versions, map drug/reaction terms to normalized IDs (retaining raw strings), and stage into processed tables.
4. **Validate:** Quality gates check schema integrity, referential integrity, date validity, and reconciliation counts before promoting records to validated analytical tables.
5. **Derive:** Statistical jobs (`PRR`/`ROR`), NLP extractors, and RAG embedding jobs write derived outputs tagged with `analysis_run_id`, model version, and source version.
6. **Serve:** FastAPI serves authorized, provenance-enriched responses to the React frontend; exports embed methodology, retrieval date, and limitations.

---

## 4. Security Boundaries

- **Boundary 1 (Client ↔ API):** All endpoints except `/health` and `/auth/login` require valid authentication; authorization is enforced server-side per role (`Administrator`, `Researcher`, `Analyst`, `Viewer`).
- **Boundary 2 (API ↔ External Sources):** Outbound ingestion adapters use explicit allowlisted URLs, timeouts, and license checks; credentials/API keys (e.g., NCBI/openFDA keys) live strictly in environment variables.
- **Boundary 3 (RAG ↔ Uploaded Documents):** Uploaded documents are validated for MIME/extension/magic bytes/size, scoped by owner/role ACLs, and treated as untrusted text (prompt-injection safeguards prevent document text from altering system behavior or bypassing ACLs).

---

## 5. Architecture Decision Records (ADRs) — Phase 0 Finalized (§6.4)

### ADR-001: Graph Storage — PostgreSQL Relational Model vs. Neo4j
- **Question (§6.4.1):** Is Neo4j needed for the first release, or are PostgreSQL relationships sufficient?
- **Decision:** **Use PostgreSQL relational tables for Release 1; defer Neo4j.**
- **Rationale:** The initial schema (~20 core entities) uses explicit many-to-many join tables and foreign keys (`medicines`, `adverse_events`, `publications`, `clinical_trials`, `interactions`, `evidence_sources`). On a 12 GB RAM laptop, running an extra JVM-based Neo4j instance adds memory and operational overhead without immediate need. Graph payloads for the frontend Knowledge Graph page can be served cleanly via indexed SQL/recursive CTE queries behind a `KnowledgeGraphRepository` interface, preserving a clean migration path to Neo4j only if multi-hop traversal latency justifies it later.

### ADR-002: RAG Orchestration — Custom Pipeline vs. LlamaIndex / LangChain
- **Question (§6.4.2):** Which RAG orchestration library, if any, provides measurable value over a small custom pipeline?
- **Decision:** **Implement a small, project-owned custom Python RAG pipeline behind internal interfaces (`DocumentParser`, `Chunker`, `Embedder`, `Retriever`, `Reranker`, `AnswerGenerator`).**
- **Rationale:** PharmaGuard AI requires strict page/passage provenance, ACL filtering at retrieval time, deterministic abstention when evidence is insufficient, and zero hidden prompt templates. A thin custom pipeline over `pgvector` + SQL hybrid search is easier to audit, test, and keep lightweight on 12 GB RAM. LlamaIndex or LangChain may be evaluated later only if benchmarked prototype metrics show measurable retrieval gains.

### ADR-003: Embedding Model Selection (Hardware, Quality & License Fit)
- **Question (§6.4.3):** Which embedding model fits hardware, quality, and license constraints?
- **Decision:** **Standardize on 384-dim or 768-dim open-license Sentence-Transformer / PubMedBERT-compatible models runnable on CPU or 4 GB VRAM, finalized via Phase 7/9 retrieval benchmark.**
- **Candidate Baseline:**
  - General fast baseline: `BAAI/bge-small-en-v1.5` (384 dims, MIT license, ~130 MB).
  - Biomedical candidate: `NeuML/pubmedbert-base-embeddings` or `pritamdeka/S-PubMedBert-MS-MARCO` (768 dims, Apache-2.0/MIT check at acquisition, ~420 MB).
- **Rationale:** Local hardware has **NVIDIA RTX 2050 (4096 MiB VRAM)** and **12 GB system RAM**. Keeping embeddings ≤768 dimensions and ≤500 MB model footprint ensures fast batch indexing on CPU or 4 GB GPU without OOM errors. `pgvector` schema will store `model_name` and `model_version` on every embedding row so models can be upgraded cleanly.

### ADR-004: Background Task Infrastructure
- **Question (§6.4.4):** Is dedicated background task infrastructure (Celery + Redis) required for the initial workload?
- **Decision:** **Defer Celery + Redis in Release 1; use CLI batch runners for ETL/ML pipelines and FastAPI `BackgroundTasks` (plus DB-backed `pipeline_runs` / `analysis_runs` status tracking) for lightweight async UI triggers.**
- **Rationale:** Initial ingestion (`openFDA`, `RxNorm`, `SIDER` slices) and local document indexing are single-user/small-team workloads. Avoiding Redis and Celery worker processes simplifies local Windows 11 development, reduces RAM usage, and keeps debugging straightforward. If scheduled multi-user long-running jobs exceed request/CLI execution later, Celery + Redis can plug into the same job-runner interface.

### ADR-005: Object / Raw File Storage Implementation
- **Question (§6.4.5):** Which object-storage implementation is appropriate for deployment?
- **Decision:** **Abstract storage behind a `StorageBackend` interface (`put`, `get`, `exists`, `checksum`), using local filesystem storage (`datasets/raw/` and `datasets/uploads/`) for Phase 1–10 local development and S3-compatible object storage (MinIO in Docker or managed S3) for staging/production deployment.**
- **Rationale:** Meets the local-first development constraint without requiring external cloud accounts or heavy extra containers on day one, while preventing local file paths from leaking into domain logic.
