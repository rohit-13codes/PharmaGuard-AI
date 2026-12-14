"""Base interface and result schema for P0/P1 ingestion adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, Field

from data_engineering.catalogue import DatasetCatalogueEntry
from data_engineering.http_client import RateLimitedHttpClient
from data_engineering.storage import StorageBackend, StoredArtifact


class ArtifactRecord(BaseModel):
    """Serializable summary of a single persisted raw artifact."""

    relative_path: str
    sha256: str
    size_bytes: int
    retrieved_at: str


class IngestionRunSummary(BaseModel):
    """Structured outcome returned by an ingestion adapter run."""

    source_key: str
    run_id: str
    started_at: str
    finished_at: str
    status: str
    records_estimated: int = 0
    artifacts: list[ArtifactRecord] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def generate_run_id(source_key: str) -> str:
    """Create a deterministic-format timestamped run identifier."""
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{source_key}_{stamp}_{uuid4().hex[:8]}"


class BaseIngestionAdapter(ABC):
    """Contract for all external source ingestion adapters."""

    source_key: str

    def __init__(
        self,
        catalogue_entry: DatasetCatalogueEntry,
        storage: StorageBackend,
        http_client: RateLimitedHttpClient,
    ) -> None:
        self.catalogue_entry = catalogue_entry
        self.storage = storage
        self.http_client = http_client

    def _record_artifact(self, stored: StoredArtifact) -> ArtifactRecord:
        return ArtifactRecord(
            relative_path=stored.relative_path,
            sha256=stored.sha256,
            size_bytes=stored.size_bytes,
            retrieved_at=stored.retrieved_at,
        )

    @abstractmethod
    def discover(self) -> dict[str, object]:
        """Verify source reachability and basic availability metadata."""

    @abstractmethod
    def ingest(self, **kwargs: object) -> IngestionRunSummary:
        """Fetch raw payloads from the source and persist them immutably."""
