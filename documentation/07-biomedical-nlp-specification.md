# 07 — Biomedical NLP Specification

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-07
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14

---

## 1. Scope & Role in Platform

The Biomedical NLP Engine (`machine_learning/nlp/`) extracts structured candidate entities and relationships from PubMed abstracts and authorized PMC Open Access / research texts.

**Critical Safety Rule (§5.3 & §5.4):**
All NLP-extracted entities and relations are **candidate outputs requiring validation**. They must **never** be merged silently into curated drug-interaction records or treated as clinically actionable warnings.

---

## 2. Target Entity & Relation Schema

### 2.1 Entity Types
| Entity Label | Description | Target Normalization |
| :--- | :--- | :--- |
| `MEDICINE` / `CHEMICAL` | Drugs, active ingredients, biologics | `RxNorm` (`rxcui`) |
| `ADVERSE_EVENT` | Reported reactions, side effects, toxicities | Controlled reaction vocabulary / `adverse_events` |
| `CONDITION` | Disease, indication, or comorbidity | Controlled condition term |

### 2.2 Relation Types (Candidate Extractions)
- `ASSOCIATED_WITH_EVENT` (`MEDICINE` → `ADVERSE_EVENT`)
- `STUDIED_FOR_CONDITION` (`MEDICINE` → `CONDITION`)
- `CO_MENTIONED_INTERACTION` (`MEDICINE` ↔ `MEDICINE`, explicitly flagged as candidate text evidence, not confirmed DDI)

---

## 3. Pipeline Design

1. **Preprocessing:** Clean unicode/whitespace, preserve character offsets against original source text, split sentences cleanly for biomedical punctuation (`e.g.`, dosages, decimal values).
2. **Baseline Extractor:** `scispaCy` / dictionary + RxNorm lexicon matcher + dependency/pattern rules.
3. **Transformer Candidate:** Compact `BioBERT` or `PubMedBERT` token-classification/NER model benchmarked against the baseline on identical held-out splits (must fit 4 GB VRAM / 12 GB RAM).
4. **Entity Normalization:** Map `MEDICINE` spans to `medicines.id` via exact + normalized lexical matching + confidence score; preserve unmapped spans cleanly.
5. **Provenance Storage:** Every extraction persists:
   - `source_document_id` / `publication_id`
   - `char_start`, `char_end`, exact `text_span`
   - `model_name`, `model_version`, `confidence`
   - `review_status` (`candidate`, `approved`, `rejected`)

---

## 4. Human-Review & Evaluation Protocol

- **Human Review:** Researchers/Analysts can inspect extracted text spans highlighted in source context and mark them `approved` or `rejected` via `PATCH /api/v1/nlp/extractions/{id}/review`.
- **Evaluation Metrics:** Report **Precision, Recall, and F1** overall and per entity/relation type (exact span and relaxed/overlap span), plus an error-category breakdown (boundary error, abbreviation ambiguity, negation miss, normalization mismatch).
- **Negation & Speculation:** Track negation/uncertainty cues (e.g., *"no significant increase in..."*) explicitly so negated mentions are not surfaced as positive adverse-event associations.
