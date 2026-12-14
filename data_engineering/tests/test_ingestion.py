"""Contract and unit tests for Phase 2 data acquisition components."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from data_engineering.catalogue import load_dataset_catalogue
from data_engineering.cli import main as cli_main
from data_engineering.http_client import RateLimitedHttpClient
from data_engineering.ingestion.openfda_adapter import OpenFDAAdapter
from data_engineering.ingestion.pubmed_adapter import PubMedAdapter
from data_engineering.ingestion.rxnorm_adapter import RxNormAdapter
from data_engineering.ingestion.sider_adapter import SiderAdapter
from data_engineering.storage import LocalStorageBackend

CATALOGUE_PATH = Path(__file__).resolve().parents[2] / "datasets" / "dataset_catalogue.json"


def test_dataset_catalogue_contains_all_p0_sources() -> None:
    catalogue = load_dataset_catalogue(CATALOGUE_PATH)
    keys = {entry.source_key: entry for entry in catalogue.entries}

    for p0_key in ("openfda", "rxnorm", "pubmed", "sider"):
        assert p0_key in keys
        assert keys[p0_key].priority == "P0"
        assert keys[p0_key].ingestion_status == "adapter_ready"
        assert keys[p0_key].known_limitations


def test_local_storage_writes_immutable_artifact_with_sha256(tmp_path: Path) -> None:
    storage = LocalStorageBackend(tmp_path)
    payload = b'{"sample": "report"}'

    stored = storage.put_raw_bytes(
        "openfda",
        "run_001",
        "page_0001.json",
        payload,
        metadata={"limit": 1},
    )

    expected_hash = hashlib.sha256(payload).hexdigest()
    assert stored.sha256 == expected_hash
    assert stored.size_bytes == len(payload)
    assert storage.exists(stored.relative_path)

    manifest = json.loads(stored.manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == expected_hash
    assert manifest["metadata"]["limit"] == 1

    with pytest.raises(FileExistsError):
        storage.put_raw_bytes("openfda", "run_001", "page_0001.json", payload)


def test_http_client_retries_on_429_and_503() -> None:
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        if attempts == 2:
            return httpx.Response(503)
        return httpx.Response(200, json={"ok": True})

    sleeps: list[float] = []
    client = RateLimitedHttpClient(
        max_retries=3,
        backoff_base_seconds=0.1,
        transport=httpx.MockTransport(handler),
        sleep_fn=sleeps.append,
    )
    resp = client.get("https://example.test/api")
    assert resp.json() == {"ok": True}
    assert attempts == 3
    assert len(sleeps) == 2


def test_openfda_adapter_paginates_and_persists_raw_pages(tmp_path: Path) -> None:
    catalogue = load_dataset_catalogue(CATALOGUE_PATH)
    entry = catalogue.get_entry("openfda")
    storage = LocalStorageBackend(tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        skip = int(request.url.params.get("skip", "0"))
        if skip == 0:
            return httpx.Response(
                200,
                json={"results": [{"safetyreportid": "1001"}, {"safetyreportid": "1002"}]},
            )
        return httpx.Response(200, json={"results": [{"safetyreportid": "1003"}]})

    client = RateLimitedHttpClient(transport=httpx.MockTransport(handler))
    adapter = OpenFDAAdapter(entry, storage, client)
    summary = adapter.ingest(
        search="patient.drug.medicinalproduct:ibuprofen",
        page_size=2,
        max_pages=3,
    )

    assert summary.status == "succeeded"
    assert summary.records_estimated == 3
    assert len(summary.artifacts) == 2
    assert storage.exists(summary.artifacts[0].relative_path)


def test_rxnorm_adapter_persists_concept_responses(tmp_path: Path) -> None:
    catalogue = load_dataset_catalogue(CATALOGUE_PATH)
    entry = catalogue.get_entry("rxnorm")
    storage = LocalStorageBackend(tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/version.json"):
            return httpx.Response(200, json={"version": "2026-12"})
        return httpx.Response(
            200,
            json={
                "drugGroup": {
                    "conceptGroup": [
                        {"conceptProperties": [{"rxcui": "5640", "name": "Ibuprofen"}]}
                    ]
                }
            },
        )

    client = RateLimitedHttpClient(transport=httpx.MockTransport(handler))
    adapter = RxNormAdapter(entry, storage, client)
    assert adapter.discover()["rxnorm_version"] == "2026-12"

    summary = adapter.ingest(drug_names=["ibuprofen"])
    assert summary.records_estimated == 1
    assert len(summary.artifacts) == 1


def test_pubmed_adapter_runs_esearch_and_efetch(tmp_path: Path) -> None:
    catalogue = load_dataset_catalogue(CATALOGUE_PATH)
    entry = catalogue.get_entry("pubmed")
    storage = LocalStorageBackend(tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        if "einfo.fcgi" in request.url.path:
            return httpx.Response(
                200,
                json={
                    "einforesult": {"dbinfo": [{"count": "37000000", "lastupdate": "2026/12/14"}]}
                },
            )
        if "esearch.fcgi" in request.url.path:
            return httpx.Response(200, json={"esearchresult": {"idlist": ["12345", "67890"]}})
        if "efetch.fcgi" in request.url.path:
            return httpx.Response(200, text="<PubmedArticleSet><PubmedArticle/></PubmedArticleSet>")
        return httpx.Response(404)

    client = RateLimitedHttpClient(transport=httpx.MockTransport(handler))
    adapter = PubMedAdapter(entry, storage, client)
    discover_info = adapter.discover()
    assert discover_info["reachable"] is True
    assert discover_info["record_count"] == "37000000"

    summary = adapter.ingest(query="ibuprofen", retmax=2)

    assert summary.records_estimated == 2
    assert len(summary.artifacts) == 2
    assert summary.artifacts[1].relative_path.endswith("articles.xml")


def test_sider_adapter_downloads_selected_files(tmp_path: Path) -> None:
    catalogue = load_dataset_catalogue(CATALOGUE_PATH)
    entry = catalogue.get_entry("sider")
    storage = LocalStorageBackend(tmp_path)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"CID100003672\tIbuprofen\n")

    client = RateLimitedHttpClient(transport=httpx.MockTransport(handler))
    adapter = SiderAdapter(
        entry,
        storage,
        client,
        file_urls={"drug_names.tsv": "https://sideeffects.embl.de/media/download/drug_names.tsv"},
    )
    summary = adapter.ingest()

    assert summary.records_estimated == 1
    assert summary.artifacts[0].relative_path.endswith("drug_names.tsv")


def test_cli_list_command(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(["list"])
    captured = capsys.readouterr().out
    assert exit_code == 0
    assert "openfda" in captured
    assert "rxnorm" in captured
