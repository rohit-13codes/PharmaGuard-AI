"""Raw-zone storage backend with SHA-256 checksums and immutable provenance manifests."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class StoredArtifact:
    """Metadata describing an immutable file written to the raw zone."""

    source_key: str
    run_id: str
    relative_path: str
    absolute_path: Path
    manifest_path: Path
    sha256: str
    size_bytes: int
    retrieved_at: str


class StorageBackend(Protocol):
    """Abstract storage interface per ADR-005 (local filesystem or S3 adapter)."""

    def put_raw_bytes(
        self,
        source_key: str,
        run_id: str,
        filename: str,
        payload: bytes,
        metadata: dict[str, Any] | None = None,
    ) -> StoredArtifact:
        """Persist immutable raw bytes and write sidecar provenance manifest."""

    def exists(self, relative_path: str) -> bool:
        """Return True if artifact exists at relative_path."""


class LocalStorageBackend:
    """Local filesystem storage under datasets/raw/<source_key>/<run_id>/."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def compute_sha256(payload: bytes) -> str:
        """Return lowercase hexadecimal SHA-256 digest."""
        return hashlib.sha256(payload).hexdigest()

    def put_raw_bytes(
        self,
        source_key: str,
        run_id: str,
        filename: str,
        payload: bytes,
        metadata: dict[str, Any] | None = None,
    ) -> StoredArtifact:
        """Write raw payload immutably (refuses overwrite) with SHA-256 manifest."""
        safe_name = Path(filename).name
        target_dir = self.base_dir / source_key / run_id
        target_dir.mkdir(parents=True, exist_ok=True)

        artifact_path = target_dir / safe_name
        if artifact_path.exists():
            raise FileExistsError(f"Immutable raw artifact already exists: {artifact_path}")

        sha256 = self.compute_sha256(payload)
        retrieved_at = datetime.now(UTC).isoformat()

        artifact_path.write_bytes(payload)

        manifest_path = target_dir / f"{safe_name}.meta.json"
        manifest_payload = {
            "source_key": source_key,
            "run_id": run_id,
            "filename": safe_name,
            "sha256": sha256,
            "size_bytes": len(payload),
            "retrieved_at": retrieved_at,
            "metadata": metadata or {},
        }
        manifest_path.write_text(
            json.dumps(manifest_payload, indent=2, sort_keys=True),
            encoding="utf-8",
        )

        relative_path = str(artifact_path.relative_to(self.base_dir)).replace("\\", "/")
        return StoredArtifact(
            source_key=source_key,
            run_id=run_id,
            relative_path=relative_path,
            absolute_path=artifact_path,
            manifest_path=manifest_path,
            sha256=sha256,
            size_bytes=len(payload),
            retrieved_at=retrieved_at,
        )

    def exists(self, relative_path: str) -> bool:
        """Check whether relative_path exists inside base_dir."""
        return (self.base_dir / relative_path).exists()
