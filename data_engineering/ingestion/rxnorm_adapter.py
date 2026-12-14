"""RxNorm REST API ingestion adapter (P0)."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime

from data_engineering.ingestion.base import (
    BaseIngestionAdapter,
    IngestionRunSummary,
    generate_run_id,
)

RXNORM_BASE_URL = "https://rxnav.nlm.nih.gov/REST"


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "term"


class RxNormAdapter(BaseIngestionAdapter):
    """Fetches standardized RxNorm drug concepts and identifiers for seed drug names."""

    source_key = "rxnorm"

    def __init__(
        self,
        catalogue_entry,
        storage,
        http_client,
        *,
        base_url: str = RXNORM_BASE_URL,
    ) -> None:
        super().__init__(catalogue_entry, storage, http_client)
        self.base_url = base_url.rstrip("/")

    def discover(self) -> dict[str, object]:
        """Verify RxNorm REST API reachability using RxNorm version endpoint."""
        url = f"{self.base_url}/version.json"
        resp = self.http_client.get(url)
        payload = resp.json()
        return {
            "source_key": self.source_key,
            "reachable": True,
            "rxnorm_version": payload.get("version"),
        }

    def ingest(
        self,
        *,
        drug_names: list[str] | None = None,
    ) -> IngestionRunSummary:
        """Query RxNorm drugs.json for each drug name and persist raw JSON payloads."""
        targets = drug_names or ["ibuprofen", "acetaminophen", "metformin", "atorvastatin"]
        started_at = datetime.now(UTC).isoformat()
        run_id = generate_run_id(self.source_key)
        artifacts = []
        concept_count = 0

        for idx, drug_name in enumerate(targets, start=1):
            url = f"{self.base_url}/drugs.json"
            resp = self.http_client.get(url, params={"name": drug_name})
            payload = resp.json()

            groups = payload.get("drugGroup", {}).get("conceptGroup", [])
            found_for_term = sum(len(g.get("conceptProperties", [])) for g in groups)
            concept_count += found_for_term

            stored = self.storage.put_raw_bytes(
                source_key=self.source_key,
                run_id=run_id,
                filename=f"{idx:03d}_{_slugify(drug_name)}.json",
                payload=json.dumps(payload, indent=2).encode("utf-8"),
                metadata={
                    "url": url,
                    "query_name": drug_name,
                    "concept_count": found_for_term,
                    "license": self.catalogue_entry.license_name,
                },
            )
            artifacts.append(self._record_artifact(stored))

        return IngestionRunSummary(
            source_key=self.source_key,
            run_id=run_id,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            status="succeeded",
            records_estimated=concept_count,
            artifacts=artifacts,
        )
