"""Biomedical NLP evaluation harness for NER, negation, and relation extraction."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from machine_learning.nlp.extractor import LexiconRuleExtractor


@dataclass(frozen=True)
class TaskMetrics:
    """Precision, recall, F1, and support counts."""

    label: str
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1: float


@dataclass(frozen=True)
class NlpEvaluationReport:
    """Full evaluation output matching PG-DOC-07 acceptance requirements."""

    dataset_name: str
    model_name: str
    model_version: str
    example_count: int
    overall_entity_metrics: TaskMetrics
    per_entity_metrics: list[TaskMetrics]
    relation_metrics: TaskMetrics
    error_categories: dict[str, int]
    limitations: list[str]


def _compute_prf(label: str, tp: int, fp: int, fn: int) -> TaskMetrics:
    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
    f1 = (
        round(2 * precision * recall / (precision + recall), 4) if (precision + recall) > 0 else 0.0
    )
    return TaskMetrics(
        label=label,
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        precision=precision,
        recall=recall,
        f1=f1,
    )


def evaluate_extractor_on_file(
    dataset_path: Path,
    extractor: LexiconRuleExtractor | None = None,
) -> NlpEvaluationReport:
    """Evaluate extractor against held-out annotated biomedical examples."""
    model = extractor or LexiconRuleExtractor()
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    examples = raw.get("examples", [])

    entity_counts: dict[str, list[int]] = {
        "MEDICINE": [0, 0, 0],
        "ADVERSE_EVENT": [0, 0, 0],
        "CONDITION": [0, 0, 0],
    }
    rel_counts = [0, 0, 0]
    errors = {
        "false_positive": 0,
        "false_negative": 0,
        "negation_mismatch": 0,
    }

    for ex in examples:
        text = ex["text"]
        pred = model.extract(text)

        gold_ent_map = {
            (e["entity_type"], e["text_span"].lower()): bool(e.get("negated", False))
            for e in ex.get("entities", [])
        }
        pred_ent_map = {(e.entity_type, e.text_span.lower()): e.negated for e in pred.entities}

        for key, gold_neg in gold_ent_map.items():
            etype = key[0]
            if key in pred_ent_map:
                entity_counts[etype][0] += 1
                if pred_ent_map[key] != gold_neg:
                    errors["negation_mismatch"] += 1
            else:
                entity_counts[etype][2] += 1
                errors["false_negative"] += 1

        for key in pred_ent_map:
            if key not in gold_ent_map:
                etype = key[0]
                entity_counts[etype][1] += 1
                errors["false_positive"] += 1

        gold_rels = {
            (
                r["relation_type"],
                r["subject_span"].lower(),
                r["object_span"].lower(),
            )
            for r in ex.get("relations", [])
        }
        pred_rels = {
            (
                r.relation_type,
                r.subject_span.lower(),
                r.object_span.lower(),
            )
            for r in pred.relations
        }
        rel_counts[0] += len(gold_rels & pred_rels)
        rel_counts[1] += len(pred_rels - gold_rels)
        rel_counts[2] += len(gold_rels - pred_rels)

    per_entity = [_compute_prf(label, *counts) for label, counts in entity_counts.items()]
    total_tp = sum(c[0] for c in entity_counts.values())
    total_fp = sum(c[1] for c in entity_counts.values())
    total_fn = sum(c[2] for c in entity_counts.values())

    return NlpEvaluationReport(
        dataset_name=raw.get("dataset_name", dataset_path.name),
        model_name=model.model_name,
        model_version=model.model_version,
        example_count=len(examples),
        overall_entity_metrics=_compute_prf("ALL_ENTITIES", total_tp, total_fp, total_fn),
        per_entity_metrics=per_entity,
        relation_metrics=_compute_prf("ALL_RELATIONS", *rel_counts),
        error_categories=errors,
        limitations=[
            "Lexicon-rule baseline does not detect unseen synonyms outside the configured "
            "vocabulary.",
            "Sentence-level relation extraction detects co-mention cues, not confirmed causality.",
            "All candidate extractions require human review before research interpretation.",
        ],
    )
