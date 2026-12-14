# 05 — Data Engineering Specification

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-05
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14

---

## 1. Four-Zone Data Architecture (§8.1)

| Zone | Storage Location | Contents | Governance Rules |
| :--- | :--- | :--- | :--- |
| **Raw** | `datasets/raw/<source>/<run_id>/` (via `StorageBackend`) | Exact unmodified API JSON pages, XML, TSV, or ZIP payloads | **Immutable.** Never edited in place; tagged with retrieval timestamp, URL, and SHA-256 checksum. |
| **Processed** | `datasets/processed/` + staging DB tables | Parsed, typed, cleaned, and normalized candidate records | Versioned transforms; every record links back to raw file ref + `pipeline_run_id`. |
| **Validated** | PostgreSQL core analytical tables | Records passing all schema, referential, and quality gates | **Default analytical source.** Rejected records go to structured quarantine/reject logs. |
| **Derived** | `safety_signals`, NLP extractions, `embeddings`, exports | Computed PRR/ROR signals, NER/RE outputs, vectors, summaries | Tagged with `analysis_run_id`, method, parameters, model version, and source version. |

---

## 2. Ten-Stage Pipeline Lifecycle (§8.2)

Every ingestion adapter under `data_engineering/` must implement this deterministic lifecycle:

1. **Discover:** Verify endpoint/file availability, current schema, and license metadata.
2. **Retrieve:** Fetch via pagination/streaming with exponential backoff, rate-limit compliance, and resumable checkpoints.
3. **Record Metadata:** Capture HTTP status, retrieval timestamp, source version, and payload SHA-256 checksum.
4. **Persist Raw:** Write untouched payload to the Raw zone.
5. **Parse & Type-Check:** Parse JSON/TSV/XML into Pydantic models; validate required fields and ISO dates.
6. **Normalize Terminology:** Map drug names to `RxNorm` (`rxcui`, `preferred_name`) and reaction terms to controlled terms where available, **always preserving `raw_drug_name` and `raw_reaction_term`**.
7. **Deduplicate & Version-Handle:**
   - For `openFDA`/`FAERS`: key on `external_report_id` (`safetyreportid`) and `report_version` (`safetyreportversion`); mark highest version `is_latest_version = TRUE` and link older versions rather than silently overwriting history.
8. **Stage:** Load processed records into staging / idempotent upsert batches.
9. **Validate Quality Gates:** Run automated quality checks; fail or quarantine on threshold breaches before promoting to Validated.
10. **Audit Run:** Record final `pipeline_runs` counts (`raw_count`, `processed_count`, `validated_count`, `rejected_count`), warnings, and `transformation_version`.

---

## 3. Minimum Data Quality Checks (§8.3)

| Check ID | Check | Failure Action |
| :--- | :--- | :--- |
| **DQ-01** | Schema & data-type validation (Pydantic) | Reject malformed record with reason code; continue batch unless systemic > threshold. |
| **DQ-02** | Required identifier & date sanity checks (no future dates beyond retrieval UTC) | Quarantine record or flag date anomaly. |
| **DQ-03** | Missingness & invalid-value profiling (% missing drug/reaction/date/country) | Log metrics in `pipeline_runs.parameters`; surface in Dataset Manager UI. |
| **DQ-04** | Duplicate & follow-up report version verification | Ensure exactly one `is_latest_version = TRUE` per `external_report_id` per source. |
| **DQ-05** | Referential integrity (report ↔ drugs ↔ reactions ↔ `evidence_source_id`) | Transaction rollback / block promotion to Validated. |
| **DQ-06** | Controlled-vocabulary mapping coverage (% mapped to `RxCUI`) | Log coverage metric; unmapped records remain searchable via raw name. |
| **DQ-07** | Unexpected distribution shift check across releases | Emit warning in `pipeline_runs` if row counts or key ratios shift sharply. |
| **DQ-08** | Zone reconciliation (`raw_count == validated_count + rejected_count + duplicate_superseded_count`) | Fail quality gate if counts do not reconcile. |
| **DQ-09** | Pipeline idempotency & restart/retry test | Re-running identical raw input yields identical Validated row counts without duplicates. |

---

## 4. Hardware-Conscious Execution Rules (§10.3)

- Stream large JSON/TSV/ZIP files iteratively (`ijson` / chunked `pandas` / `csv` generators) rather than loading full archives into memory (12 GB RAM ceiling).
- Commit database upserts in bounded chunks (e.g., 500–2,000 rows per transaction).
- Keep P0 initial `openFDA` slice bounded (e.g., configurable query/date window or curated drug cohort of 5,000–50,000 reports) so end-to-end local ingestion completes in minutes.
