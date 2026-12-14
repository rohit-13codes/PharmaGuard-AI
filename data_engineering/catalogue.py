"""Dataset catalogue loader and schema validator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class DatasetCatalogueEntry(BaseModel):
    """Schema matching Blueprint §7.3 dataset catalogue fields."""

    source_key: str
    source_name: str
    owner: str
    official_url: str
    dataset_or_api_id: str
    priority: Literal["P0", "P1", "P2"]
    version_or_release_date: str
    retrieval_timestamp: str | None = None
    license_name: str
    license_url: str
    permitted_use: str
    attribution: str
    format: str
    schema_reference: str
    update_frequency: str
    primary_keys: list[str] = Field(min_length=1)
    known_limitations: str
    ingestion_status: Literal["planned", "adapter_ready", "acquired", "validated", "retired"]
    checksum_sha256: str | None = None
    transformation_version: str
    responsible_maintainer: str


class DatasetCatalogue(BaseModel):
    """Top-level dataset catalogue document."""

    catalogue_version: str
    updated_at: str
    entries: list[DatasetCatalogueEntry]

    def get_entry(self, source_key: str) -> DatasetCatalogueEntry:
        """Return entry for source_key or raise KeyError."""
        for entry in self.entries:
            if entry.source_key == source_key:
                return entry
        raise KeyError(f"Unknown dataset source_key: {source_key}")


def load_dataset_catalogue(path: Path) -> DatasetCatalogue:
    """Load and validate dataset_catalogue.json."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return DatasetCatalogue.model_validate(raw)
