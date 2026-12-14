"""Command-line entrypoint for dataset catalogue inspection and P0 ingestion."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from data_engineering.catalogue import load_dataset_catalogue
from data_engineering.http_client import RateLimitedHttpClient
from data_engineering.ingestion.clinicaltrials_adapter import ClinicalTrialsAdapter
from data_engineering.ingestion.openfda_adapter import OpenFDAAdapter
from data_engineering.ingestion.pmc_oa_adapter import PmcOpenAccessAdapter
from data_engineering.ingestion.pubmed_adapter import PubMedAdapter
from data_engineering.ingestion.rxnorm_adapter import RxNormAdapter
from data_engineering.ingestion.sider_adapter import SiderAdapter
from data_engineering.pipelines.etl_runner import run_openfda_etl, run_rxnorm_etl
from data_engineering.pipelines.research_etl import run_clinicaltrials_etl, run_pubmed_etl
from data_engineering.pipelines.sider_etl import run_sider_etl
from data_engineering.storage import LocalStorageBackend

DEFAULT_ROOT = Path(__file__).resolve().parent.parent


def build_adapter(
    source_key: str,
    *,
    catalogue_path: Path,
    raw_dir: Path,
    http_client: RateLimitedHttpClient,
):
    """Instantiate the requested ingestion adapter from catalogue config."""
    catalogue = load_dataset_catalogue(catalogue_path)
    entry = catalogue.get_entry(source_key)
    storage = LocalStorageBackend(raw_dir)

    if source_key == "openfda":
        return OpenFDAAdapter(
            entry,
            storage,
            http_client,
            api_key=os.getenv("OPENFDA_API_KEY") or None,
        )
    if source_key == "rxnorm":
        return RxNormAdapter(entry, storage, http_client)
    if source_key == "pubmed":
        return PubMedAdapter(
            entry,
            storage,
            http_client,
            api_key=os.getenv("NCBI_API_KEY") or None,
        )
    if source_key == "sider":
        return SiderAdapter(entry, storage, http_client)
    if source_key == "clinicaltrials":
        return ClinicalTrialsAdapter(entry, storage, http_client)
    if source_key == "pmc_oa":
        return PmcOpenAccessAdapter(
            entry,
            storage,
            http_client,
            api_key=os.getenv("NCBI_API_KEY") or None,
        )
    raise ValueError(f"No ingestion adapter implemented yet for source: {source_key}")


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="PharmaGuard AI Data Acquisition CLI")
    parser.add_argument(
        "--catalogue",
        type=Path,
        default=DEFAULT_ROOT / "datasets" / "dataset_catalogue.json",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=DEFAULT_ROOT / "datasets" / "raw",
    )

    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="List configured dataset catalogue sources")

    discover_cmd = sub.add_parser("discover", help="Check live reachability of a source")
    discover_cmd.add_argument(
        "source",
        choices=["openfda", "rxnorm", "pubmed", "sider", "clinicaltrials", "pmc_oa"],
    )

    ingest_cmd = sub.add_parser("ingest", help="Run raw ingestion for a configured source")
    ingest_cmd.add_argument(
        "source",
        choices=["openfda", "rxnorm", "pubmed", "sider", "clinicaltrials", "pmc_oa"],
    )
    ingest_cmd.add_argument("--query", default=None, help="Search query or drug filter")
    ingest_cmd.add_argument("--limit", type=int, default=20, help="Page size / max results")
    ingest_cmd.add_argument("--max-pages", type=int, default=1, help="Max pages")

    etl_cmd = sub.add_parser("etl", help="Transform, validate, and load raw files into DB")
    etl_cmd.add_argument(
        "source",
        choices=["openfda", "rxnorm", "pubmed", "clinicaltrials", "sider"],
    )
    etl_cmd.add_argument("--raw-run-dir", type=Path, required=True, help="Raw run directory")
    etl_cmd.add_argument("--run-id", default=None, help="Deterministic ETL run identifier")
    etl_cmd.add_argument(
        "--db-url",
        default=os.getenv("DATABASE_URL") or "sqlite:///./pharmaguard_dev.db",
        help="SQLAlchemy database URL",
    )

    args = parser.parse_args(argv)

    if args.command == "etl":
        catalogue = load_dataset_catalogue(args.catalogue)
        entry = catalogue.get_entry(args.source)
        run_id = args.run_id or f"{args.source}_etl_{args.raw_run_dir.name}"
        engine = create_engine(args.db_url)
        with Session(engine) as session:
            if args.source == "rxnorm":
                run = run_rxnorm_etl(
                    session,
                    entry=entry,
                    raw_run_dir=args.raw_run_dir,
                    etl_run_id=run_id,
                )
            elif args.source == "openfda":
                run = run_openfda_etl(
                    session,
                    entry=entry,
                    raw_run_dir=args.raw_run_dir,
                    etl_run_id=run_id,
                )
            elif args.source == "pubmed":
                run = run_pubmed_etl(
                    session,
                    entry=entry,
                    raw_run_dir=args.raw_run_dir,
                    etl_run_id=run_id,
                )
            elif args.source == "clinicaltrials":
                run = run_clinicaltrials_etl(
                    session,
                    entry=entry,
                    raw_run_dir=args.raw_run_dir,
                    etl_run_id=run_id,
                )
            else:
                run = run_sider_etl(
                    session,
                    entry=entry,
                    raw_run_dir=args.raw_run_dir,
                    etl_run_id=run_id,
                )
            session.commit()
            print(
                f"ETL {run.pipeline_name} ({run.external_run_id}): "
                f"status={run.status} raw={run.raw_count} "
                f"validated={run.validated_count} rejected={run.rejected_count} "
                f"superseded={run.superseded_count}"
            )
        engine.dispose()
        return 0

    if args.command == "list":
        catalogue = load_dataset_catalogue(args.catalogue)
        for entry in catalogue.entries:
            line = (
                f"[{entry.priority}] {entry.source_key:16s} | "
                f"{entry.ingestion_status:13s} | {entry.source_name}"
            )
            print(line)
        return 0

    with RateLimitedHttpClient(min_interval_seconds=0.35) as client:
        adapter = build_adapter(
            args.source,
            catalogue_path=args.catalogue,
            raw_dir=args.raw_dir,
            http_client=client,
        )
        if args.command == "discover":
            print(adapter.discover())
            return 0

        if args.source == "openfda":
            summary = adapter.ingest(
                search=args.query,
                page_size=args.limit,
                max_pages=args.max_pages,
            )
        elif args.source == "rxnorm":
            drugs = [d.strip() for d in args.query.split(",")] if args.query else None
            summary = adapter.ingest(drug_names=drugs)
        elif args.source == "pubmed":
            summary = adapter.ingest(
                query=args.query or "ibuprofen[Title/Abstract] AND adverse effects",
                retmax=args.limit,
            )
        elif args.source == "clinicaltrials":
            summary = adapter.ingest(
                query=args.query,
                page_size=args.limit,
                max_pages=args.max_pages,
            )
        elif args.source == "pmc_oa":
            ids = [i.strip() for i in args.query.split(",")] if args.query else []
            summary = adapter.ingest(pmcids=ids)
        else:
            summary = adapter.ingest()

        print(summary.model_dump_json(indent=2))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
