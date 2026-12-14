"""Baseline biomedical NER, negation detection, and candidate relation extractor."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from machine_learning.nlp.preprocessor import split_sentences_with_offsets

EntityLabel = Literal["MEDICINE", "ADVERSE_EVENT", "CONDITION"]
RelationLabel = Literal[
    "ASSOCIATED_WITH_EVENT",
    "STUDIED_FOR_CONDITION",
    "CO_MENTIONED_INTERACTION",
]

NLP_CANDIDATE_CAVEAT = (
    "Model outputs are unvalidated candidate extractions requiring human review; "
    "co-mention does not establish drug interaction or causality."
)

DEFAULT_MEDICINE_TERMS = [
    "ibuprofen",
    "acetaminophen",
    "paracetamol",
    "metformin",
    "atorvastatin",
    "aspirin",
    "warfarin",
    "naproxen",
    "lisinopril",
    "omeprazole",
    "amoxicillin",
    "clopidogrel",
]

DEFAULT_ADVERSE_EVENT_TERMS = [
    "gastric ulcer",
    "gastrointestinal bleeding",
    "gi bleeding",
    "hepatotoxicity",
    "liver injury",
    "nausea",
    "vomiting",
    "headache",
    "rash",
    "anaphylaxis",
    "acute kidney injury",
    "lactic acidosis",
    "myopathy",
    "bleeding",
    "dizziness",
]

DEFAULT_CONDITION_TERMS = [
    "osteoarthritis",
    "rheumatoid arthritis",
    "type 2 diabetes",
    "diabetes mellitus",
    "hypertension",
    "hyperlipidemia",
    "chronic pain",
    "atrial fibrillation",
    "fever",
]

_NEGATION_PATTERNS = (
    re.compile(r"\bno\b", re.IGNORECASE),
    re.compile(r"\bnot\b", re.IGNORECASE),
    re.compile(r"\bwithout\b", re.IGNORECASE),
    re.compile(r"\babsent\b", re.IGNORECASE),
    re.compile(r"\bno significant increase\b", re.IGNORECASE),
    re.compile(r"\bruled out\b", re.IGNORECASE),
    re.compile(r"\bunlikely\b", re.IGNORECASE),
)

_INTERACTION_CUE_RE = re.compile(
    r"\b(?:interact|interaction|co-?administer|concomitant|combined with|with)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ExtractedEntity:
    """Candidate biomedical entity span."""

    entity_type: EntityLabel
    text_span: str
    char_start: int
    char_end: int
    negated: bool
    confidence: float


@dataclass(frozen=True)
class ExtractedRelation:
    """Candidate biomedical relation between two extracted entities in one sentence."""

    relation_type: RelationLabel
    subject_span: str
    subject_type: EntityLabel
    object_span: str
    object_type: EntityLabel
    char_start: int
    char_end: int
    negated: bool
    confidence: float


@dataclass(frozen=True)
class ExtractionOutput:
    """Full NLP extraction bundle with model metadata."""

    model_name: str
    model_version: str
    entities: list[ExtractedEntity] = field(default_factory=list)
    relations: list[ExtractedRelation] = field(default_factory=list)
    caveat: str = NLP_CANDIDATE_CAVEAT


def _compile_lexicon_pattern(terms: list[str]) -> re.Pattern[str] | None:
    cleaned = sorted({t.strip() for t in terms if t.strip()}, key=len, reverse=True)
    if not cleaned:
        return None
    escaped = "|".join(re.escape(term) for term in cleaned)
    return re.compile(rf"(?<![A-Za-z0-9])(?:{escaped})(?![A-Za-z0-9])", re.IGNORECASE)


def _is_span_negated(sentence_text: str, rel_start: int) -> bool:
    """Check negation cues in a 45-character window preceding an entity mention."""
    window = sentence_text[max(0, rel_start - 45) : rel_start]
    return any(pat.search(window) for pat in _NEGATION_PATTERNS)


class LexiconRuleExtractor:
    """Hardware-lightweight baseline NER & relation extractor (CPU-friendly, deterministic)."""

    model_name = "pharmaguard-lexicon-rule-baseline"
    model_version = "0.1.0"

    def __init__(
        self,
        *,
        medicine_terms: list[str] | None = None,
        adverse_event_terms: list[str] | None = None,
        condition_terms: list[str] | None = None,
    ) -> None:
        self._patterns: list[tuple[EntityLabel, re.Pattern[str] | None, float]] = [
            ("MEDICINE", _compile_lexicon_pattern(medicine_terms or DEFAULT_MEDICINE_TERMS), 0.90),
            (
                "ADVERSE_EVENT",
                _compile_lexicon_pattern(adverse_event_terms or DEFAULT_ADVERSE_EVENT_TERMS),
                0.85,
            ),
            (
                "CONDITION",
                _compile_lexicon_pattern(condition_terms or DEFAULT_CONDITION_TERMS),
                0.82,
            ),
        ]

    def extract(self, text: str) -> ExtractionOutput:
        """Extract candidate entities and sentence-level relations with exact offsets."""
        sentences = split_sentences_with_offsets(text)
        entities: list[ExtractedEntity] = []
        relations: list[ExtractedRelation] = []

        for sent in sentences:
            sent_entities: list[ExtractedEntity] = []
            occupied: list[tuple[int, int]] = []

            for label, pattern, base_conf in self._patterns:
                if pattern is None:
                    continue
                for match in pattern.finditer(sent.text):
                    abs_start = sent.char_start + match.start()
                    abs_end = sent.char_start + match.end()
                    if any(not (abs_end <= s or abs_start >= e) for s, e in occupied):
                        continue
                    occupied.append((abs_start, abs_end))
                    negated = _is_span_negated(sent.text, match.start())
                    ent = ExtractedEntity(
                        entity_type=label,
                        text_span=text[abs_start:abs_end],
                        char_start=abs_start,
                        char_end=abs_end,
                        negated=negated,
                        confidence=base_conf,
                    )
                    sent_entities.append(ent)
                    entities.append(ent)

            sent_entities.sort(key=lambda item: item.char_start)
            meds = [e for e in sent_entities if e.entity_type == "MEDICINE"]
            events = [e for e in sent_entities if e.entity_type == "ADVERSE_EVENT"]
            conds = [e for e in sent_entities if e.entity_type == "CONDITION"]

            for med in meds:
                for ae in events:
                    relations.append(
                        ExtractedRelation(
                            relation_type="ASSOCIATED_WITH_EVENT",
                            subject_span=med.text_span,
                            subject_type="MEDICINE",
                            object_span=ae.text_span,
                            object_type="ADVERSE_EVENT",
                            char_start=min(med.char_start, ae.char_start),
                            char_end=max(med.char_end, ae.char_end),
                            negated=med.negated or ae.negated,
                            confidence=0.75,
                        )
                    )
                for cond in conds:
                    relations.append(
                        ExtractedRelation(
                            relation_type="STUDIED_FOR_CONDITION",
                            subject_span=med.text_span,
                            subject_type="MEDICINE",
                            object_span=cond.text_span,
                            object_type="CONDITION",
                            char_start=min(med.char_start, cond.char_start),
                            char_end=max(med.char_end, cond.char_end),
                            negated=med.negated or cond.negated,
                            confidence=0.72,
                        )
                    )

            if len(meds) >= 2 and _INTERACTION_CUE_RE.search(sent.text):
                for idx in range(len(meds) - 1):
                    m1 = meds[idx]
                    m2 = meds[idx + 1]
                    if m1.text_span.lower() == m2.text_span.lower():
                        continue
                    relations.append(
                        ExtractedRelation(
                            relation_type="CO_MENTIONED_INTERACTION",
                            subject_span=m1.text_span,
                            subject_type="MEDICINE",
                            object_span=m2.text_span,
                            object_type="MEDICINE",
                            char_start=m1.char_start,
                            char_end=m2.char_end,
                            negated=m1.negated or m2.negated,
                            confidence=0.68,
                        )
                    )

        entities.sort(key=lambda item: item.char_start)
        return ExtractionOutput(
            model_name=self.model_name,
            model_version=self.model_version,
            entities=entities,
            relations=relations,
        )
