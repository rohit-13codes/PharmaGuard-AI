"""SIDER TSV/TSV.GZ parser for curated drug-side-effect reference mappings."""

from __future__ import annotations

import gzip
from pathlib import Path

from pydantic import BaseModel


class ParsedSiderSideEffect(BaseModel):
    """Curated drug-side-effect pair parsed from SIDER files."""

    stitch_compound_id: str
    drug_name: str
    umls_concept_id: str
    meddra_type: str
    side_effect_name: str


def _read_lines(path: Path) -> list[str]:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
            return fh.read().splitlines()
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def parse_sider_drug_names(path: Path) -> dict[str, str]:
    """Parse SIDER drug_names.tsv into stitch_id -> preferred drug name."""
    mapping: dict[str, str] = {}
    for line in _read_lines(path):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) >= 2:
            stitch_id = parts[0].strip()
            name = parts[1].strip()
            if stitch_id and name:
                mapping[stitch_id] = name
    return mapping


def parse_sider_side_effects(
    se_path: Path,
    *,
    drug_names: dict[str, str],
    max_records: int | None = None,
) -> list[ParsedSiderSideEffect]:
    """Parse SIDER meddra_all_se.tsv(.gz) rows (preferring PT terms)."""
    records: list[ParsedSiderSideEffect] = []
    seen: set[tuple[str, str]] = set()

    for line in _read_lines(se_path):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 6:
            continue
        stitch_flat = parts[0].strip()
        stitch_stereo = parts[1].strip()
        umls_id = parts[2].strip()
        meddra_type = parts[3].strip().upper()
        side_effect_name = parts[5].strip()

        if meddra_type and meddra_type != "PT":
            continue
        drug_name = drug_names.get(stitch_flat) or drug_names.get(stitch_stereo)
        if not drug_name or not side_effect_name:
            continue
        dedup_key = (drug_name.lower(), side_effect_name.lower())
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        records.append(
            ParsedSiderSideEffect(
                stitch_compound_id=stitch_flat or stitch_stereo,
                drug_name=drug_name,
                umls_concept_id=umls_id,
                meddra_type=meddra_type or "PT",
                side_effect_name=side_effect_name,
            )
        )
        if max_records is not None and len(records) >= max_records:
            break
    return records
