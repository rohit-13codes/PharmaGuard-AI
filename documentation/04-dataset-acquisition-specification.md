# 04 — Dataset Acquisition Specification

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-04
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14

---

## 1. Acquisition Strategy & Priorities

Data acquisition is strictly **priority-tiered** and **license-verified** before ingestion:
- **P0 (Initial Vertical Slice):** Required for the first working pharmacovigilance workflow.
- **P1 (Evidence & Research Expansion):** Added once P0 is stable and validated.
- **P2 (Optional Enrichment):** Added only when a specific validated use case justifies storage and maintenance.

No source may be ingested without recording an entry in the **Dataset Catalogue** (`evidence_sources`).

---

## 2. Source Inventory

| Source | Purpose | Priority | Official Access Resource | Expected Format |
| :--- | :--- | :--- | :--- | :--- |
| **openFDA Drug Event API** | Adverse-event reports & API-based initial ingestion | **P0** | `https://open.fda.gov/apis/drug/event/` | REST JSON |
| **RxNorm** | Standardized drug names, ingredients & RxCUI IDs | **P0** | `https://www.nlm.nih.gov/research/umls/rxnorm/` | REST API / RRF files |
| **PubMed** | Biomedical publication metadata & abstracts | **P0** | `https://pubmed.ncbi.nlm.nih.gov/download/` & NCBI E-utilities (`NBK25501`) | XML / JSON |
| **SIDER** | Drug–side-effect reference mappings | **P0/P1** | `https://sideeffects.embl.de/download/` | TSV / GZ |
| **FDA FAERS Quarterly Files** | Detailed relational safety analysis beyond API sampling | **P1** | `https://www.fda.gov/drugs/fdas-adverse-event-reporting-system-faers/fda-adverse-event-reporting-system-faers-latest-quarterly-data-files` | ZIP (ASCII/XML) |
| **PMC Open Access** | Full-text biomedical articles with suitable reuse licenses | **P1** | `https://pmc.ncbi.nlm.nih.gov/tools/openftlist/` | XML / Tar.gz |
| **ClinicalTrials.gov** | Registered clinical study records, interventions & results | **P1** | `https://clinicaltrials.gov/data-api` | REST JSON v2 |
| **India PvPI** | Indian pharmacovigilance public guidance & ADR forms | **P1** | `https://www.ipc.gov.in/PvPI/adr.html` | HTML / PDF |
| **PubChem** | Compound identifiers & chemical properties | **P2** | `https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest` | REST JSON |
| **ChEMBL** | Molecules, targets, assays & bioactivity | **P2** | `https://www.ebi.ac.uk/chembl/` | REST JSON / SQLite |

---

## 3. Source-Specific Cautions & Licensing Rules (§7.2)

1. **openFDA / FDA FAERS:** Spontaneous reports do **not** establish causality, incidence, or prevalence. Reporting rates are influenced by publicity, market volume, duplicate submissions, and follow-up report versions. Must preserve `safetyreportid` and `safetyreportversion`.
2. **SIDER:** Verify current download terms and license notice per file before ingestion; retain attribution in `evidence_sources`.
3. **RxNorm:** Review UMLS/RxNorm release access conditions and vocabulary license restrictions before redistributing bundled derivatives.
4. **PubMed:** Metadata/abstracts follow NLM usage rules; article full-text copyright remains separate from PubMed abstracts.
5. **PMC Open Access:** **Only** ingest full-text articles whose individual license (`CC BY`, `CC0`, etc. in OA file list) permits the intended research/RAG use; store license tag per article.
6. **ClinicalTrials.gov:** Clearly distinguish registered trial protocols from posted results and peer-reviewed publications.
7. **PubChem & ChEMBL:** Preserve source attribution and retrieval version/date.
8. **India PvPI:** Public guidance documents and ADR reporting forms do **not** imply access to restricted patient-level or internal PvPI programme databases.

---

## 4. Dataset Catalogue Schema (§7.3)

Every dataset tracked in `evidence_sources` and `documentation/dataset-catalogue.json` (or YAML) must record:

| Field | Requirement |
| :--- | :--- |
| `source_name` | Human-readable source name |
| `owner` | Publishing organization (e.g., FDA, NLM/NCBI, EMBL, IPC) |
| `official_url` | Canonical source documentation/endpoint URL |
| `dataset_or_api_id` | Specific endpoint, quarterly release ID, or file name |
| `version_or_release_date` | Exact release version or API snapshot date |
| `retrieval_timestamp` | UTC ISO-8601 timestamp of acquisition |
| `license_name` & `license_url` | Verified terms/license reference |
| `permitted_use` | Summary of allowed internal/research/redistribution rights |
| `attribution` | Required citation/attribution text |
| `format` & `schema_reference` | File/API format and schema version |
| `update_frequency` | Quarterly, daily, static, etc. |
| `primary_keys` | Source record identifier fields |
| `known_limitations` | Mandatory caveats surfaced in UI and exports |
| `ingestion_status` | `planned`, `acquired`, `validated`, `retired` |
| `checksum_sha256` | File/payload SHA-256 fingerprint |
| `transformation_version` | Parser/normalizer code version |
| `responsible_maintainer` | Team/role owner |

---

## 5. Acquisition Verification Checklist (Gate Before Phase 2 Ingestion)

- [ ] Confirm live endpoint reachability, pagination limits, and API key/rate-limit rules (e.g., openFDA 240 req/min without key vs. with key; NCBI 3 req/s without key vs. 10 req/s with `NCBI_API_KEY`).
- [ ] Verify local disk budget before downloading bulk files (target P0 slice < 2 GB raw).
- [ ] Never commit raw downloaded archives, API keys, or restricted documents to Git (`datasets/raw/` is `.gitignore`d; manifest + checksums are committed).
