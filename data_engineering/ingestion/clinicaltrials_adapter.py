"""ClinicalTrials.gov API v2 ingestion adapter (P1)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from data_engineering.ingestion.base import (
    BaseIngestionAdapter,
    IngestionRunSummary,
    generate_run_id,
)

CLINICALTRIALS_API_URL = "https://clinicaltrials.gov/api/v2/studies"


class ClinicalTrialsAdapter(BaseIngestionAdapter):
    """Fetches clinical study records and posted summary results via ClinicalTrials.gov API v2."""

    source_key = "clinicaltrials"

    def __init__(
        self,
        catalogue_entry,
        storage,
        http_client,
        *,
        base_url: str = CLINICALTRIALS_API_URL,
    ) -> None:
        super().__init__(catalogue_entry, storage, http_client)
        self.base_url = base_url

    def discover(self) -> dict[str, object]:
        """Verify ClinicalTrials.gov v2 API availability."""
        resp = self.http_client.get(
            self.base_url,
            params={"pageSize": 1, "countTotal": "true"},
        )
        payload = resp.json()
        return {
            "source_key": self.source_key,
            "reachable": True,
            "total_studies": payload.get("totalCount"),
        }

    def ingest(
        self,
        *,
        query: str | None = None,
        page_size: int = 20,
        max_pages: int = 2,
    ) -> IngestionRunSummary:
        """Paginate ClinicalTrials.gov studies and persist raw JSON pages."""
        if page_size < 1 or page_size > 100:
            raise ValueError("ClinicalTrials.gov page_size must be between 1 and 100.")
        if max_pages < 1:
            raise ValueError("max_pages must be at least 1.")

        started_at = datetime.now(UTC).isoformat()
        run_id = generate_run_id(self.source_key)
        artifacts = []
        total_studies = 0
        next_token: str | None = None

        for page_idx in range(1, max_pages + 1):
            params: dict[str, Any] = {"pageSize": page_size, "countTotal": "true"}
            if query:
                params["query.term"] = query
            if next_token:
                params["pageToken"] = next_token

            resp = self.http_client.get(self.base_url, params=params)
            payload = resp.json()
            studies = payload.get("studies") or []
            if not studies:
                break

            stored = self.storage.put_raw_bytes(
                source_key=self.source_key,
                run_id=run_id,
                filename=f"studies_page_{page_idx:04d}.json",
                payload=json.dumps(payload, indent=2).encode("utf-8"),
                metadata={
                    "url": self.base_url,
                    "query": query,
                    "study_count": len(studies),
                    "license": self.catalogue_entry.license_name,
                },
            )
            artifacts.append(self._record_artifact(stored))
            total_studies += len(studies)
            next_token = payload.get("nextPageToken")
            if not next_token:
                break

        return IngestionRunSummary(
            source_key=self.source_key,
            run_id=run_id,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            status="succeeded",
            records_estimated=total_studies,
            artifacts=artifacts,
        )
