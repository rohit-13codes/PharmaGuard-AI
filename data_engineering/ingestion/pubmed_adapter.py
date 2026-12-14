"""PubMed NCBI E-utilities ingestion adapter (P0)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from data_engineering.ingestion.base import (
    BaseIngestionAdapter,
    IngestionRunSummary,
    generate_run_id,
)

EUTILS_BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


class PubMedAdapter(BaseIngestionAdapter):
    """Runs two-step ESearch + EFetch retrieval for PubMed abstracts and metadata."""

    source_key = "pubmed"

    def __init__(
        self,
        catalogue_entry,
        storage,
        http_client,
        *,
        api_key: str | None = None,
        base_url: str = EUTILS_BASE_URL,
    ) -> None:
        super().__init__(catalogue_entry, storage, http_client)
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def _base_params(self) -> dict[str, Any]:
        params: dict[str, Any] = {"tool": "pharmaguard_ai"}
        if self.api_key:
            params["api_key"] = self.api_key
        return params

    def discover(self) -> dict[str, object]:
        """Verify PubMed E-utilities availability via einfo."""
        url = f"{self.base_url}/einfo.fcgi"
        params = {**self._base_params(), "db": "pubmed", "retmode": "json"}
        resp = self.http_client.get(url, params=params)
        payload = resp.json()
        db_info = payload.get("einforesult", {}).get("dbinfo", {})
        if isinstance(db_info, list):
            db_info = db_info[0] if db_info else {}
        return {
            "source_key": self.source_key,
            "reachable": True,
            "record_count": db_info.get("count"),
            "last_update": db_info.get("lastupdate"),
        }

    def ingest(
        self,
        *,
        query: str = "ibuprofen[Title/Abstract] AND adverse effects",
        retmax: int = 20,
    ) -> IngestionRunSummary:
        """Search PubMed IDs and fetch full XML records into raw storage."""
        if retmax < 1 or retmax > 500:
            raise ValueError("retmax must be between 1 and 500 for P0 slices.")

        started_at = datetime.now(UTC).isoformat()
        run_id = generate_run_id(self.source_key)
        artifacts = []
        warnings: list[str] = []

        esearch_url = f"{self.base_url}/esearch.fcgi"
        search_params = {
            **self._base_params(),
            "db": "pubmed",
            "term": query,
            "retmax": retmax,
            "retmode": "json",
        }
        search_resp = self.http_client.get(esearch_url, params=search_params)
        search_payload = search_resp.json()
        pmids: list[str] = search_payload.get("esearchresult", {}).get("idlist", [])

        stored_search = self.storage.put_raw_bytes(
            source_key=self.source_key,
            run_id=run_id,
            filename="esearch.json",
            payload=json.dumps(search_payload, indent=2).encode("utf-8"),
            metadata={"url": esearch_url, "query": query, "pmid_count": len(pmids)},
        )
        artifacts.append(self._record_artifact(stored_search))

        if pmids:
            efetch_url = f"{self.base_url}/efetch.fcgi"
            fetch_params = {
                **self._base_params(),
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "xml",
            }
            fetch_resp = self.http_client.get(efetch_url, params=fetch_params)
            stored_xml = self.storage.put_raw_bytes(
                source_key=self.source_key,
                run_id=run_id,
                filename="articles.xml",
                payload=fetch_resp.content,
                metadata={
                    "url": efetch_url,
                    "pmids": pmids,
                    "license": self.catalogue_entry.license_name,
                },
            )
            artifacts.append(self._record_artifact(stored_xml))
        else:
            warnings.append("ESearch returned zero PMIDs for the supplied query.")

        return IngestionRunSummary(
            source_key=self.source_key,
            run_id=run_id,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            status="succeeded",
            records_estimated=len(pmids),
            artifacts=artifacts,
            warnings=warnings,
        )
