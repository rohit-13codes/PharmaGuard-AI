"""Unit and evaluation tests for Biomedical NLP preprocessor, extractor, and evaluator."""

from __future__ import annotations

from pathlib import Path

from machine_learning.evaluation.nlp_eval import evaluate_extractor_on_file
from machine_learning.nlp.extractor import LexiconRuleExtractor
from machine_learning.nlp.preprocessor import split_sentences_with_offsets

EVAL_SAMPLE_PATH = Path(__file__).resolve().parents[1] / "datasets" / "nlp_eval_sample.json"


def test_sentence_splitter_preserves_exact_offsets_and_abbreviations() -> None:
    text = "Ibuprofen (e.g. 200 mg.) caused nausea. Metformin showed no hepatotoxicity."
    spans = split_sentences_with_offsets(text)
    assert len(spans) == 2
    assert text[spans[0].char_start : spans[0].char_end] == spans[0].text
    assert text[spans[1].char_start : spans[1].char_end] == spans[1].text


def test_extractor_captures_entities_negation_and_candidate_relations() -> None:
    text = "Concomitant warfarin with ibuprofen caused gastric ulcer, without anaphylaxis."
    extractor = LexiconRuleExtractor()
    out = extractor.extract(text)

    by_span = {e.text_span.lower(): e for e in out.entities}
    assert by_span["warfarin"].entity_type == "MEDICINE"
    assert by_span["ibuprofen"].entity_type == "MEDICINE"
    assert by_span["gastric ulcer"].negated is False
    assert by_span["anaphylaxis"].negated is True

    for ent in out.entities:
        assert text[ent.char_start : ent.char_end] == ent.text_span

    rel_types = {r.relation_type for r in out.relations}
    assert "ASSOCIATED_WITH_EVENT" in rel_types
    assert "CO_MENTIONED_INTERACTION" in rel_types


def test_heldout_evaluation_reports_precision_recall_f1_and_errors() -> None:
    report = evaluate_extractor_on_file(EVAL_SAMPLE_PATH)
    assert report.example_count == 5
    assert report.overall_entity_metrics.f1 >= 0.9
    assert report.relation_metrics.f1 >= 0.9
    assert set(report.error_categories.keys()) == {
        "false_positive",
        "false_negative",
        "negation_mismatch",
    }
