# 03 — Database Design Specification

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-03
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Engine:** PostgreSQL 16+ with `pgvector` extension
- **Migrations:** Alembic (SQLAlchemy 2.x)

---

## 1. Design Principles (§9.2)

1. **Stable Surrogate PKs + External IDs:** Every core table uses an internal UUID or `BIGSERIAL` primary key while preserving external identifiers (`rxcui`, `safetyreportid`, `pmid`, `nct_id`, etc.) with unique/indexed constraints per source.
2. **Raw + Normalized Coexistence:** Always store original source strings (e.g., `raw_drug_name`, `raw_reaction_term`) alongside normalized foreign keys (`medicine_id`, `adverse_event_id`) so mappings are auditable and reversible.
3. **Explicit Many-to-Many Tables:** Model drug–ingredient, report–drug, report–reaction, and graph relationships explicitly.
4. **Timezone-Aware Timestamps:** Use `TIMESTAMPTZ` everywhere (`UTC` stored).
5. **Provenance Foreign Keys:** All derived records (`safety_signals`, `embeddings`, NLP extractions) reference `evidence_source_id`, `pipeline_run_id`, or `analysis_run_id`.
6. **Separation of Concerns:** User identity and audit logs are separated from scientific/research content tables.

---

## 2. Entity-Relationship Overview

```text
users <--- user_roles ---> roles
  |
  +---> research_queries / audit_logs / documents (owner_id)

evidence_sources <--- pipeline_runs
       |
       +---> safety_reports ---> safety_report_drugs ---> medicines ---> drug_ingredients
       |                    |                        +--> drug_identifiers
       |                    +---> safety_report_reactions ---> adverse_events
       |                    +---> safety_report_outcomes
       +---> publications
       +---> clinical_trials
       +---> interactions (curated)
       +---> documents ---> document_chunks ---> embeddings (pgvector)

analysis_runs ---> safety_signals (medicine_id, adverse_event_id, PRR/ROR, bounds, caveats)
```

---

## 3. Core Tables & Schema Specification

### 3.1 Identity, Access & Governance
| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `users` | `id (UUID PK)`, `email (UNIQUE)`, `password_hash (Argon2id)`, `full_name`, `is_active`, `created_at`, `updated_at` | User accounts. |
| `roles` | `id (SERIAL PK)`, `name (UNIQUE: admin/researcher/analyst/viewer)`, `description` | RBAC role definitions. |
| `user_roles` | `user_id (FK)`, `role_id (FK)`, `assigned_at`, `assigned_by` (Composite PK) | User-to-role assignments. |
| `audit_logs` | `id (BIGSERIAL PK)`, `actor_user_id (FK nullable)`, `action`, `resource_type`, `resource_id`, `ip_address`, `metadata (JSONB)`, `created_at` | Immutable security & admin audit trail. |

### 3.2 Standardized Terminology & Drugs
| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `medicines` | `id (UUID PK)`, `preferred_name`, `rxcui (INDEX)`, `tty`, `is_generic`, `normalized_at`, `evidence_source_id (FK)` | Canonical medicine concepts. |
| `drug_ingredients` | `id (UUID PK)`, `medicine_id (FK)`, `ingredient_name`, `ingredient_rxcui`, `strength_info` | Active ingredient mappings. |
| `drug_identifiers` | `id (UUID PK)`, `medicine_id (FK)`, `id_type (RxCUI/NDC/UNII/PubChem/ChEMBL)`, `id_value`, `source_name` | Cross-walk external identifiers. |
| `adverse_events` | `id (UUID PK)`, `preferred_term`, `meddra_pt_code (nullable)`, `soc_term (nullable)`, `source_vocabulary` | Normalized reaction/AE terms. |

### 3.3 Provenance & Ingestion Metadata
| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `evidence_sources` | `id (UUID PK)`, `source_key (openfda/faers/rxnorm/sider/pubmed/pmc/ctgov)`, `name`, `license_name`, `license_url`, `version`, `retrieved_at`, `checksum_sha256`, `raw_location`, `limitations` | Dataset catalogue & source provenance. |
| `pipeline_runs` | `id (UUID PK)`, `evidence_source_id (FK)`, `pipeline_name`, `status (running/succeeded/failed)`, `started_at`, `finished_at`, `raw_count`, `processed_count`, `validated_count`, `rejected_count`, `parameters (JSONB)`, `error_summary` | Reproducible ETL run log. |
| `analysis_runs` | `id (UUID PK)`, `run_type (prr_ror/nlp_ner/rag_eval)`, `initiated_by (FK users)`, `code_version`, `model_version`, `parameters (JSONB)`, `status`, `created_at`, `completed_at` | Reproducible analytical/ML run log. |

### 3.4 Pharmacovigilance Core
| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `safety_reports` | `id (UUID PK)`, `evidence_source_id (FK)`, `pipeline_run_id (FK)`, `external_report_id`, `report_version`, `is_latest_version (BOOL)`, `parent_report_id (nullable)`, `receive_date`, `receipt_date`, `serious (BOOL)`, `country`, `reporter_qualification`, `raw_payload_ref`, `created_at` | Deduplicated/version-tracked adverse-event reports. |
| `safety_report_drugs` | `id (UUID PK)`, `safety_report_id (FK)`, `medicine_id (FK nullable)`, `raw_drug_name`, `drug_characterization (suspect/concomitant/interacting)`, `route`, `indication`, `mapping_confidence`, `mapping_method` | Drugs listed on each report. |
| `safety_report_reactions` | `id (UUID PK)`, `safety_report_id (FK)`, `adverse_event_id (FK nullable)`, `raw_reaction_term`, `outcome_code`, `mapping_confidence` | Reported reactions per report. |
| `safety_report_outcomes` | `id (UUID PK)`, `safety_report_id (FK)`, `outcome_type (death/hospitalization/life_threatening/disability/other)`, `raw_code` | Standardized serious outcome flags. |
| `safety_signals` | `id (UUID PK)`, `analysis_run_id (FK)`, `medicine_id (FK)`, `adverse_event_id (FK)`, `metric_type (PRR/ROR)`, `a_count`, `b_count`, `c_count`, `d_count`, `estimate`, `ci_lower_95`, `ci_upper_95`, `threshold_met (BOOL)`, `limitations_note`, `created_at` | Disproportionality calculations with full 2×2 contingency counts (`a,b,c,d`). |

### 3.5 Literature, Trials, Curated Interactions & Knowledge Graph
| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `publications` | `id (UUID PK)`, `evidence_source_id (FK)`, `pmid (UNIQUE nullable)`, `pmcid (nullable)`, `doi`, `title`, `abstract`, `journal`, `pub_date`, `authors (JSONB)`, `license_info`, `source_url`, `is_open_access (BOOL)` | PubMed & PMC OA bibliographic records. |
| `clinical_trials` | `id (UUID PK)`, `evidence_source_id (FK)`, `nct_id (UNIQUE)`, `title`, `status`, `phase`, `conditions (JSONB)`, `interventions (JSONB)`, `has_posted_results (BOOL)`, `start_date`, `completion_date`, `source_url` | ClinicalTrials.gov study records. |
| `interactions` | `id (UUID PK)`, `evidence_source_id (FK)`, `medicine_a_id (FK)`, `medicine_b_id (FK nullable)`, `adverse_event_id (FK nullable)`, `interaction_type (curated_ddi/drug_side_effect)`, `classification`, `evidence_text`, `review_status (curated/candidate_nlp/verified/rejected)`, `is_nlp_candidate (BOOL)`, `limitations` | Curated interaction & side-effect evidence (strictly flagged if NLP candidate). |

### 3.6 Documents, RAG & Saved Research
| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `documents` | `id (UUID PK)`, `owner_user_id (FK)`, `evidence_source_id (FK nullable)`, `visibility (private/shared/public)`, `title`, `file_name`, `mime_type`, `file_size_bytes`, `sha256`, `storage_uri`, `page_count`, `ingestion_status`, `created_at` | Uploaded or licensed research documents. |
| `document_chunks` | `id (UUID PK)`, `document_id (FK)`, `chunk_index`, `page_number`, `section_heading`, `content_text`, `char_start`, `char_end`, `token_count`, `tsv (TSVECTOR)` | Page-preserving chunks + full-text search vector. |
| `embeddings` | `id (UUID PK)`, `chunk_id (FK UNIQUE/per-model)`, `model_name`, `model_version`, `dimensions`, `embedding (VECTOR(384))`, `created_at` | Vector embeddings for `pgvector` HNSW/IVFFlat search. |
| `research_queries` | `id (UUID PK)`, `user_id (FK)`, `query_type`, `title`, `query_payload (JSONB)`, `created_at` | Saved searches and research sessions. |

---

## 4. Indexing & Performance Strategy

- **B-Tree Indexes:** `medicines(rxcui)`, `medicines(preferred_name gin_trgm_ops)` (via `pg_trgm` for fast prefix/fuzzy drug search), `safety_reports(external_report_id, report_version)`, `safety_reports(receive_date)`, `safety_report_drugs(medicine_id)`, `safety_report_reactions(adverse_event_id)`, `publications(pmid)`, `clinical_trials(nct_id)`.
- **GIN Indexes:** `document_chunks(tsv)` for hybrid keyword+semantic RAG retrieval, `clinical_trials(conditions)`, `clinical_trials(interventions)`.
- **Vector Index:** `pgvector` HNSW index (`vector_cosine_ops`) on `embeddings(embedding)` sized cleanly for local RAM.

---

## 5. Schema Migration & Retention Rules

- All DDL changes must go through **Alembic** forward/downgrade migrations (`database/migrations/`).
- No manual production schema edits.
- Seed scripts (`database/seeds/`) populate initial RBAC roles (`admin`, `researcher`, `analyst`, `viewer`) idempotently.
- Retention: Raw/validated public safety datasets retain version history until explicitly retired; private user-uploaded documents support user-triggered deletion cascading cleanly to `document_chunks` and `embeddings`, with audit log recording.
