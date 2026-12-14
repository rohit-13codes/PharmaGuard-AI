# Biomedical NLP Model Card & Annotation Guide

- **Model:** `pharmaguard-lexicon-rule-baseline` (`v0.1.0`)
- **Evaluation Dataset:** `machine_learning/datasets/nlp_eval_sample.json` (internal synthetic held-out benchmark)
- **Hardware Fit:** Runs deterministically on CPU (< 20 MB memory footprint), leaving GPU/VRAM available for optional future PubMedBERT inference.

## 1. Entity & Relation Annotation Guidelines
- **`MEDICINE`:** Active ingredients, generic names, or brand names normalized to RxNorm where available.
- **`ADVERSE_EVENT`:** Reported reactions, toxicities, or side effects (e.g., *gastric ulcer*, *hepatotoxicity*, *myopathy*).
- **`CONDITION`:** Clinical indications or comorbidities (e.g., *osteoarthritis*, *type 2 diabetes*, *hypertension*).
- **Negation (`negated=true`):** Mark when preceded within the local clause by explicit negation cues (*no*, *not*, *without*, *absent*, *ruled out*, *unlikely*).
- **Candidate Relations (`review_status=candidate`):**
  - `ASSOCIATED_WITH_EVENT` (`MEDICINE` → `ADVERSE_EVENT` in same sentence)
  - `STUDIED_FOR_CONDITION` (`MEDICINE` → `CONDITION` in same sentence)
  - `CO_MENTIONED_INTERACTION` (`MEDICINE` ↔ `MEDICINE` with interaction cue in same sentence)

## 2. Intended Use & Prohibited Interpretations
- **Intended Use:** Candidate entity/relation highlighting and triage for researchers reviewing abstracts and authorized documents.
- **Prohibited Use:** Must **never** be treated as validated clinical drug-interaction warnings, causality proof, or prescribing guidance. Unseen drug synonyms require lexicon expansion or benchmarked transformer NER (`BioBERT`/`PubMedBERT`).
