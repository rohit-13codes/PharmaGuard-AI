"""openFDA Drug Event API ingestion adapter (P0)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import httpx

from data_engineering.ingestion.base import (
    BaseIngestionAdapter,
    IngestionRunSummary,
    generate_run_id,
)

OPENFDA_EVENT_URL = "https://api.fda.gov/drug/event.json"


class OpenFDAAdapter(BaseIngestionAdapter):
    """Fetches paginated drug adverse-event reports from openFDA."""

    source_key = "openfda"

    def __init__(
        self,
        catalogue_entry,
        storage,
        http_client,
        *,
        api_key: str | None = None,
        base_url: str = OPENFDA_EVENT_URL,
    ) -> None:
        super().__init__(catalogue_entry, storage, http_client)
        self.api_key = api_key
        self.base_url = base_url

    def _build_params(
        self,
        *,
        search: str | None,
        limit: int,
        skip: int,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit, "skip": skip}
        if search:
            params["search"] = search
        if self.api_key:
            params["api_key"] = self.api_key
        return params

    def discover(self) -> dict[str, object]:
        """Check openFDA Drug Event API reachability and total available count."""
        params = self._build_params(search=None, limit=1, skip=0)
        resp = self.http_client.get(self.base_url, params=params)
        payload = resp.json()
        meta = payload.get("meta", {})
        return {
            "source_key": self.source_key,
            "reachable": True,
            "last_updated": meta.get("last_updated"),
            "total_results": meta.get("results", {}).get("total"),
        }

    def ingest(
        self,
        *,
        search: str | None = None,
        page_size: int = 100,
        max_pages: int = 2,
    ) -> IngestionRunSummary:
        """Fetch up to max_pages pages from openFDA and write immutable raw JSON files."""
        if page_size < 1 or page_size > 1000:
            raise ValueError("openFDA page_size must be between 1 and 1000.")
        if max_pages < 1:
            raise ValueError("max_pages must be at least 1.")

        started_at = datetime.now(UTC).isoformat()
        run_id = generate_run_id(self.source_key)
        artifacts = []
        warnings: list[str] = []
        total_fetched = 0

        for page_idx in range(max_pages):
            skip = page_idx * page_size
            params = self._build_params(search=search, limit=page_size, skip=skip)
            try:
                response = self.http_client.get(self.base_url, params=params)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404 and page_idx > 0:
                    warnings.append(f"Stopped pagination at skip={skip}: no further records.")
                    break
                raise

            payload = response.json()
            results = payload.get("results", [])
            if not results:
                break

            stored = self.storage.put_raw_bytes(
                source_key=self.source_key,
                run_id=run_id,
                filename=f"page_{page_idx + 1:04d}.json",
                payload=json.dumps(payload, indent=2).encode("utf-8"),
                metadata={
                    "url": self.base_url,
                    "search": search,
                    "limit": page_size,
                    "skip": skip,
                    "record_count": len(results),
                    "license": self.catalogue_entry.license_name,
                },
            )
            artifacts.append(self._record_artifact(stored))
            total_fetched += len(results)

            if len(results) < page_size:
                break

        return IngestionRunSummary(
            source_key=self.source_key,
            run_id=run_id,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            status="succeeded",
            records_estimated=total_fetched,
            artifacts=artifacts,
            warnings=warnings,
        )
