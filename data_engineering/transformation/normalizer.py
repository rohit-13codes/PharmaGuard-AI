"""Deterministic lexical and RxCUI-backed drug and reaction normalization."""

from __future__ import annotations

import re

_WHITESPACE_RE = re.compile(r"\s+")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")
_DOSAGE_SUFFIX_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|%)\b.*$",
    re.IGNORECASE,
)


def normalize_key(term: str) -> str:
    """Create canonical lowercase whitespace-collapsed lookup key."""
    cleaned = _NON_ALNUM_RE.sub(" ", term.lower())
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def extract_base_medicine_key(raw_drug_name: str) -> str:
    """Strip common trailing strength/formulation suffixes for fallback drug matching."""
    stripped = _DOSAGE_SUFFIX_RE.sub("", raw_drug_name).strip()
    return normalize_key(stripped or raw_drug_name)
