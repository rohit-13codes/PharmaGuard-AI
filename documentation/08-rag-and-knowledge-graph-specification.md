# 08 — RAG and Knowledge Graph Specification

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-08
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14

---

## 1. AI Research Assistant & RAG Architecture (`rag_engine/`)

Per **ADR-002**, PharmaGuard AI uses a lightweight, project-owned Python RAG pipeline backed by **PostgreSQL + `pgvector`**.

### 1.1 Ten-Step Processing Flow (§11.1)
1. **Validate Upload:** Accept only authorized `.pdf`, `.txt`, and `.md` files; verify MIME type, magic bytes, and size limit (e.g., max 25 MB per file in local release).
2. **Extract Text:** Parse text page-by-page (`pypdf` / `pymupdf`) preserving `page_number`, document title, and SHA-256 fingerprint.
3. **Conservative Clean:** Normalize broken line wraps/control characters without altering numbers, drug names, or citations; retain pointer to raw document.
4. **Chunking:** Structure-aware chunking (e.g., ~400–600 tokens with ~60-token overlap), preserving `section_heading`, `page_number`, `char_start`, `char_end`.
5. **Embed:** Generate dense vectors using the versioned embedding model (ADR-003 baseline: 384-dim `BAAI/bge-small-en-v1.5`, benchmarked against biomedical candidates).
6. **Index:** Store chunks (`TSVECTOR` + metadata) in `document_chunks` and vectors in `embeddings` (`pgvector`).
7. **Hybrid Retrieve:** Combine `pgvector` cosine similarity and PostgreSQL `ts_rank` keyword search, strictly pre-filtered by user/role document access permissions (`owner_user_id` or `visibility = shared/public`).
8. **Rerank & Filter:** Optional lightweight cross-encoder reranker (or RRF fusion) + source-quality/license metadata filters.
9. **Grounded Generation:** Pass only top-k retrieved passages (with explicit `[doc_id:page:chunk_id]` tags) to the configured LLM/generator with strict citation instructions.
10. **Verify Citations & Abstain:** Post-process output to ensure every cited ID maps to a real retrieved chunk. If retrieval scores fall below threshold or passages do not support an answer, return an explicit **insufficient-evidence abstention response**.

### 1.2 Mandatory RAG Safeguards (§11.2)
- Every citation must resolve to an ingested source document, passage, and page number.
- Never fabricate references, quotes, or page numbers.
- Clearly distinguish: *(a) direct source findings*, *(b) model interpretation*, and *(c) general background*.
- Display source publication date, source type, and limitations.
- **Prompt-Injection Defense:** Treat uploaded documents as **untrusted data**; strip/ignore instruction-like directives inside documents and never allow document text to alter system rules or ACLs.
- **Access Isolation:** User A's private uploaded documents are never retrievable by User B.
- **Separate Evaluation:** Evaluate retrieval (`Recall@k`, `MRR`, `nDCG`) independently from answer faithfulness, citation correctness, and abstention accuracy on a curated QA test set.

---

## 2. Knowledge Graph Specification (`knowledge_graph/`)

Per **ADR-001**, Release 1 models the knowledge graph natively in **PostgreSQL** behind a `KnowledgeGraphRepository` interface.

### 2.1 Node Types (§9.3)
- `Medicine` (`medicines`)
- `Ingredient` (`drug_ingredients`)
- `AdverseEvent` (`adverse_events`)
- `Publication` (`publications`)
- `ClinicalTrial` (`clinical_trials`)
- `EvidenceSource` (`evidence_sources`)
- `Document` (`documents`)

### 2.2 Typed Edges & Provenance
| Edge Type | Source → Target | Backing Table / Provenance |
| :--- | :--- | :--- |
| `HAS_INGREDIENT` | `Medicine` → `Ingredient` | `drug_ingredients` (`RxNorm`) |
| `HAS_REPORTED_REACTION` | `Medicine` → `AdverseEvent` | `safety_reports` / `safety_signals` (`openFDA`/`FAERS`, non-causal) |
| `DISCUSSES` | `Publication` → `Medicine` / `AdverseEvent` | `publications` + reviewed/tagged links |
| `STUDIED_IN` | `Medicine` → `ClinicalTrial` | `clinical_trials` (`ClinicalTrials.gov`) |
| `HAS_DOCUMENTED_INTERACTION` | `Medicine` ↔ `Medicine` / `AdverseEvent` | `interactions` (`SIDER` / curated sources) |
| `SUPPORTED_BY` | Any relationship → `EvidenceSource` / `Document` | `evidence_source_id` / `document_id` |

### 2.3 Graph Visual & Semantic Safeguards
- Every edge payload returned to the UI carries `evidence_type` (`spontaneous_report`, `statistical_signal`, `curated_reference`, `clinical_trial`, `literature`, `nlp_candidate`), `source_version`, and `review_status`.
- Edge styling and tooltips must distinguish **curated evidence** from **statistical association** and **unvalidated NLP candidates**; no edge may imply causality unless the underlying curated evidence explicitly establishes it.
