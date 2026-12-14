"""Offset-preserving biomedical text preprocessing."""

from __future__ import annotations

import re
from dataclasses import dataclass

_SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_ABBREVIATIONS = ("e.g.", "i.e.", "vs.", "dr.", "fig.", "et al.", "mg.")


@dataclass(frozen=True)
class SentenceSpan:
    """Sentence slice with exact character offsets into the original text."""

    text: str
    char_start: int
    char_end: int


def split_sentences_with_offsets(text: str) -> list[SentenceSpan]:
    """Split biomedical text into sentences while preserving exact character offsets."""
    if not text or not text.strip():
        return []

    spans: list[SentenceSpan] = []
    start = 0
    for match in _SENTENCE_BOUNDARY_RE.finditer(text):
        boundary = match.start()
        prefix_lower = text[max(0, boundary - 12) : boundary].lower()
        if any(prefix_lower.endswith(abbr) for abbr in _ABBREVIATIONS):
            continue
        segment = text[start:boundary].strip()
        if segment:
            seg_start = text.index(segment, start)
            spans.append(
                SentenceSpan(
                    text=segment,
                    char_start=seg_start,
                    char_end=seg_start + len(segment),
                )
            )
        start = match.end()

    tail = text[start:].strip()
    if tail:
        tail_start = text.index(tail, start)
        spans.append(
            SentenceSpan(
                text=tail,
                char_start=tail_start,
                char_end=tail_start + len(tail),
            )
        )
    return spans
