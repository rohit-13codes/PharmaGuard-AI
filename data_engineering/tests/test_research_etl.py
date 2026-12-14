"""Contract and ETL tests for ClinicalTrials.gov, PubMed XML, and PMC Open Access."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models import Base, ClinicalTrial, Publication  # noqa: E402

from data_engineering.catalogue import load_dataset_catalogue  # noqa: E402
from data_engineering.http_client import RateLimitedHttpClient  # noqa: E402
from data_engineering.ingestion.clinicaltrials_adapter import ClinicalTrialsAdapter  # noqa: E402
from data_engineering.ingestion.pmc_oa_adapter import (  # noqa: E402
    PmcOpenAccessAdapter,
    is_permissive_oa_license,
)
from data_engineering.pipelines.research_etl import (  # noqa: E402
    run_clinicaltrials_etl,
    run_pubmed_etl,
)
from data_engineering.storage import LocalStorageBackend  # noqa: E402

CATALOGUE_PATH = REPO_ROOT / "datasets" / "dataset_catalogue.json"


def test_pmc_oa_adapter_enforces_permissive_license_filter(tmp_path: Path) -> None:
    assert is_permissive_oa_license("CC BY") is True
    assert is_permissive_oa_license("CC BY-NC-ND") is True  # contains CC BY
    assert is_permissive_oa_license("ALL RIGHTS RESERVED") is False

    catalogue = load_dataset_catalogue(CATALOGUE_PATH)
    entry = catalogue.get_entry("pmc_oa")
    storage = LocalStorageBackend(tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        if "oa.fcgi" in request.url.path:
            pmcid = request.url.params.get("id")
            if pmcid == "PMC1001":
                return httpx.Response(
                    200,
                    text='<OA><record id="PMC1001" license="CC BY"/></OA>',
                )
            return httpx.Response(
                200,
                text='<OA><record id="PMC9999" license="NO-REUSE"/></OA>',
            )
        if "efetch.fcgi" in request.url.path:
            return httpx.Response(200, text="<pmc-articleset><article/></pmc-articleset>")
        return httpx.Response(404)

    client = RateLimitedHttpClient(transport=httpx.MockTransport(handler))
    adapter = PmcOpenAccessAdapter(entry, storage, client)
    summary = adapter.ingest(pmcids=["PMC1001", "PMC9999"])

    assert summary.records_estimated == 1
    assert len(summary.artifacts) == 1
    assert summary.artifacts[0].relative_path.endswith("PMC1001.xml")
    assert len(summary.warnings) == 1
    assert "PMC9999" in summary.warnings[0]


def test_clinicaltrials_adapter_and_research_etls_are_idempotent(tmp_path: Path) -> None:
    catalogue = load_dataset_catalogue(CATALOGUE_PATH)
    ct_entry = catalogue.get_entry("clinicaltrials")
    pm_entry = catalogue.get_entry("pubmed")
    storage = LocalStorageBackend(tmp_path / "raw")

    def ct_handler(request: httpx.Request) -> httpx.Response:
        token = request.url.params.get("pageToken")
        if not token:
            return httpx.Response(
                200,
                json={
                    "totalCount": 2,
                    "nextPageToken": "page2",
                    "studies": [
                        {
                            "hasResults": True,
                            "protocolSection": {
                                "identificationModule": {
                                    "nctId": "NCT01234567",
                                    "briefTitle": "Ibuprofen Safety Study",
                                },
                                "statusModule": {
                                    "overallStatus": "COMPLETED",
                                    "startDateStruct": {"date": "2023-05-01"},
                                },
                                "designModule": {"phases": ["PHASE3"]},
                                "conditionsModule": {"conditions": ["Pain"]},
                                "armsInterventionsModule": {
                                    "interventions": [{"name": "Ibuprofen"}]
                                },
                            },
                        }
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "totalCount": 2,
                "studies": [
                    {
                        "hasResults": False,
                        "protocolSection": {
                            "identificationModule": {
                                "nctId": "NCT07654321",
                                "briefTitle": "Metformin Observational Cohort",
                            },
                            "statusModule": {"overallStatus": "RECRUITING"},
                        },
                    }
                ],
            },
        )

    ct_client = RateLimitedHttpClient(transport=httpx.MockTransport(ct_handler))
    ct_adapter = ClinicalTrialsAdapter(ct_entry, storage, ct_client)
    ct_summary = ct_adapter.ingest(query="ibuprofen", page_size=1, max_pages=3)
    assert ct_summary.records_estimated == 2
    assert len(ct_summary.artifacts) == 2

    pm_raw_dir = tmp_path / "raw_pubmed"
    pm_raw_dir.mkdir()
    (pm_raw_dir / "articles.xml").write_text(
        """<PubmedArticleSet>
          <PubmedArticle>
            <MedlineCitation>
              <PMID>39000111</PMID>
              <Article>
                <Journal>
                  <JournalIssue><PubDate><Year>2025</Year><Month>Feb</Month><Day>10</Day></PubDate></JournalIssue>
                  <Title>Journal of Pharmacovigilance</Title>
                </Journal>
                <ArticleTitle>Safety signal evaluation of ibuprofen</ArticleTitle>
                <Abstract><AbstractText>Observed gastrointestinal reports.</AbstractText></Abstract>
                <AuthorList>
                  <Author><LastName>Rao</LastName><ForeName>A</ForeName></Author>
                </AuthorList>
              </Article>
            </MedlineCitation>
            <PubmedData>
              <ArticleIdList>
                <ArticleId IdType="pmc">PMC1001</ArticleId>
                <ArticleId IdType="doi">10.1000/pg.1</ArticleId>
              </ArticleIdList>
            </PubmedData>
          </PubmedArticle>
        </PubmedArticleSet>""",
        encoding="utf-8",
    )

    engine = create_engine(f"sqlite:///{(tmp_path / 'research_etl.db').as_posix()}")
    Base.metadata.create_all(engine)

    ct_raw_dir = storage.base_dir / "clinicaltrials" / ct_summary.run_id
    with Session(engine) as session:
        pm_run_1 = run_pubmed_etl(
            session,
            entry=pm_entry,
            raw_run_dir=pm_raw_dir,
            etl_run_id="pm_etl_1",
        )
        pm_run_2 = run_pubmed_etl(
            session,
            entry=pm_entry,
            raw_run_dir=pm_raw_dir,
            etl_run_id="pm_etl_2",
        )
        ct_run_1 = run_clinicaltrials_etl(
            session,
            entry=ct_entry,
            raw_run_dir=ct_raw_dir,
            etl_run_id="ct_etl_1",
        )
        ct_run_2 = run_clinicaltrials_etl(
            session,
            entry=ct_entry,
            raw_run_dir=ct_raw_dir,
            etl_run_id="ct_etl_2",
        )
        session.commit()

        assert pm_run_1.validated_count == 1
        assert pm_run_2.validated_count == 0
        assert ct_run_1.validated_count == 2
        assert ct_run_2.validated_count == 0
        assert session.scalar(select(func.count(Publication.id))) == 1
        assert session.scalar(select(func.count(ClinicalTrial.id))) == 2
        assert (
            json.loads((ct_raw_dir / "studies_page_0001.json").read_text(encoding="utf-8"))[
                "totalCount"
            ]
            == 2
        )

    engine.dispose()
