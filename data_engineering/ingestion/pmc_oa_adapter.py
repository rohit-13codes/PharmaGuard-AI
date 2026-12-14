"""PMC Open Access license-filtered ingestion adapter (P1)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import UTC, datetime

from data_engineering.ingestion.base import (
    BaseIngestionAdapter,
    IngestionRunSummary,
    generate_run_id,
)

PMC_OA_SERVICE_URL = "https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi"
PMC_EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
PERMISSIVE_LICENSE_TOKENS = ("CC BY", "CC0", "PUBLIC DOMAIN")


def is_permissive_oa_license(license_text: str | None) -> bool:
    """Return True only when an article license explicitly permits open-access reuse."""
    if not license_text:
        return False
    upper = license_text.upper()
    return any(token in upper for token in PERMISSIVE_LICENSE_TOKENS)


class PmcOpenAccessAdapter(BaseIngestionAdapter):
    """Retrieves PMC Open Access full text strictly after verifying article reuse license."""

    source_key = "pmc_oa"

    def __init__(
        self,
        catalogue_entry,
        storage,
        http_client,
        *,
        oa_url: str = PMC_OA_SERVICE_URL,
        efetch_url: str = PMC_EFETCH_URL,
        api_key: str | None = None,
    ) -> None:
        super().__init__(catalogue_entry, storage, http_client)
        self.oa_url = oa_url
        self.efetch_url = efetch_url
        self.api_key = api_key

    def discover(self) -> dict[str, object]:
        """Check PMC OA service reachability."""
        resp = self.http_client.get(self.oa_url, params={"id": "PMC13901"})
        return {
            "source_key": self.source_key,
            "reachable": resp.status_code == 200,
        }

    def ingest(self, *, pmcids: list[str] | None = None) -> IngestionRunSummary:
        """Verify per-article license via OA endpoint and fetch full-text XML only if permitted."""
        targets = pmcids or []
        started_at = datetime.now(UTC).isoformat()
        run_id = generate_run_id(self.source_key)
        artifacts = []
        warnings: list[str] = []
        ingested_count = 0

        for pmcid in targets:
            norm_id = pmcid.strip().upper()
            if not norm_id.startswith("PMC"):
                norm_id = f"PMC{norm_id}"

            oa_resp = self.http_client.get(self.oa_url, params={"id": norm_id})
            root = ET.fromstring(oa_resp.text)
            record = root.find(".//record")
            if record is None:
                warnings.append(f"{norm_id}: not listed in PMC Open Access service; skipped.")
                continue

            license_val = record.attrib.get("license", "")
            if not is_permissive_oa_license(license_val):
                warnings.append(
                    f"{norm_id}: license '{license_val or 'unspecified'}' not in permissive "
                    "allowlist; skipped."
                )
                continue

            fetch_params = {"db": "pmc", "id": norm_id, "retmode": "xml"}
            if self.api_key:
                fetch_params["api_key"] = self.api_key
            xml_resp = self.http_client.get(self.efetch_url, params=fetch_params)
            stored = self.storage.put_raw_bytes(
                source_key=self.source_key,
                run_id=run_id,
                filename=f"{norm_id}.xml",
                payload=xml_resp.content,
                metadata={
                    "pmcid": norm_id,
                    "license": license_val,
                    "source_url": f"https://pmc.ncbi.nlm.nih.gov/articles/{norm_id}/",
                },
            )
            artifacts.append(self._record_artifact(stored))
            ingested_count += 1

        return IngestionRunSummary(
            source_key=self.source_key,
            run_id=run_id,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            status="succeeded",
            records_estimated=ingested_count,
            artifacts=artifacts,
            warnings=warnings,
        )
