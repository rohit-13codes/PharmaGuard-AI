"""SIDER Side Effect Resource ingestion adapter (P0/P1)."""

from __future__ import annotations

from datetime import UTC, datetime

from data_engineering.ingestion.base import (
    BaseIngestionAdapter,
    IngestionRunSummary,
    generate_run_id,
)

SIDER_DEFAULT_FILES = {
    "meddra_all_se.tsv.gz": "https://sideeffects.embl.de/media/download/meddra_all_se.tsv.gz",
    "drug_names.tsv": "https://sideeffects.embl.de/media/download/drug_names.tsv",
}


class SiderAdapter(BaseIngestionAdapter):
    """Downloads SIDER reference tables with attribution and license metadata."""

    source_key = "sider"

    def __init__(
        self,
        catalogue_entry,
        storage,
        http_client,
        *,
        file_urls: dict[str, str] | None = None,
    ) -> None:
        super().__init__(catalogue_entry, storage, http_client)
        self.file_urls = file_urls or dict(SIDER_DEFAULT_FILES)

    def discover(self) -> dict[str, object]:
        """Verify SIDER download page reachability."""
        resp = self.http_client.get(self.catalogue_entry.official_url)
        return {
            "source_key": self.source_key,
            "reachable": resp.status_code == 200,
            "files_configured": list(self.file_urls.keys()),
        }

    def ingest(
        self,
        *,
        filenames: list[str] | None = None,
    ) -> IngestionRunSummary:
        """Download selected SIDER files into raw storage with attribution metadata."""
        selected = filenames or list(self.file_urls.keys())
        started_at = datetime.now(UTC).isoformat()
        run_id = generate_run_id(self.source_key)
        artifacts = []

        for filename in selected:
            if filename not in self.file_urls:
                raise KeyError(f"Unconfigured SIDER file: {filename}")
            url = self.file_urls[filename]
            resp = self.http_client.get(url)
            stored = self.storage.put_raw_bytes(
                source_key=self.source_key,
                run_id=run_id,
                filename=filename,
                payload=resp.content,
                metadata={
                    "url": url,
                    "license": self.catalogue_entry.license_name,
                    "attribution": self.catalogue_entry.attribution,
                },
            )
            artifacts.append(self._record_artifact(stored))

        return IngestionRunSummary(
            source_key=self.source_key,
            run_id=run_id,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            status="succeeded",
            records_estimated=len(artifacts),
            artifacts=artifacts,
        )
