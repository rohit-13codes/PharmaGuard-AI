"""Integration and unit tests for Phase 3 database schema, migrations, and ETL."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
DATABASE_DIR = REPO_ROOT / "database"
for p in (BACKEND_DIR, DATABASE_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from app.models import (  # noqa: E402
    AdverseEvent,
    Base,
    Medicine,
    Role,
    SafetyReport,
    SafetyReportDrug,
)
from seeds.seed_roles import seed_roles  # noqa: E402

from data_engineering.catalogue import load_dataset_catalogue  # noqa: E402
from data_engineering.pipelines.etl_runner import (  # noqa: E402
    run_openfda_etl,
    run_rxnorm_etl,
)
from data_engineering.transformation.normalizer import (  # noqa: E402
    extract_base_medicine_key,
    normalize_key,
)

CATALOGUE_PATH = REPO_ROOT / "datasets" / "dataset_catalogue.json"


def test_normalizer_handles_dosage_and_punctuation() -> None:
    assert normalize_key("Ibuprofen  (USP)") == "ibuprofen usp"
    assert extract_base_medicine_key("Ibuprofen 200 MG Oral Tablet") == "ibuprofen"


def test_alembic_migrations_upgrade_and_downgrade(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(DATABASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(DATABASE_DIR / "migrations"))

    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    assert {
        "users",
        "roles",
        "medicines",
        "safety_reports",
        "safety_signals",
        "documents",
    } <= tables
    engine.dispose()

    command.downgrade(cfg, "base")
    engine = create_engine(db_url)
    remaining = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert remaining == set()
    engine.dispose()


def test_seed_roles_is_idempotent(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'roles.db').as_posix()}")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        first = seed_roles(session)
        second = seed_roles(session)
        session.commit()
        count = session.scalar(select(func.count(Role.id)))

    assert first == 4
    assert second == 0
    assert count == 4
    engine.dispose()


def test_rxnorm_and_openfda_etl_are_idempotent_and_version_aware(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'etl.db').as_posix()}")
    Base.metadata.create_all(engine)

    catalogue = load_dataset_catalogue(CATALOGUE_PATH)
    rxnorm_entry = catalogue.get_entry("rxnorm")
    openfda_entry = catalogue.get_entry("openfda")

    rx_dir = tmp_path / "raw_rxnorm"
    rx_dir.mkdir()
    (rx_dir / "001_ibuprofen.json").write_text(
        json.dumps(
            {
                "drugGroup": {
                    "conceptGroup": [
                        {
                            "tty": "IN",
                            "conceptProperties": [{"rxcui": "5640", "name": "Ibuprofen"}],
                        }
                    ]
                }
            }
        ),
        encoding="utf-8",
    )

    fda_dir_v1 = tmp_path / "raw_openfda_v1"
    fda_dir_v1.mkdir()
    (fda_dir_v1 / "page_0001.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "safetyreportid": "REP-100",
                        "safetyreportversion": "1",
                        "receivedate": "20250115",
                        "serious": "1",
                        "seriousnesshospitalization": "1",
                        "occurcountry": "US",
                        "patient": {
                            "drug": [
                                {
                                    "medicinalproduct": "Ibuprofen 200 MG Tablet",
                                    "drugcharacterization": "1",
                                    "openfda": {"rxcui": ["5640"]},
                                }
                            ],
                            "reaction": [{"reactionmeddrapt": "Nausea"}],
                        },
                    },
                    {
                        "safetyreportid": "REP-BAD-FUTURE",
                        "safetyreportversion": "1",
                        "receivedate": "20990101",
                        "patient": {
                            "drug": [{"medicinalproduct": "Aspirin"}],
                            "reaction": [{"reactionmeddrapt": "Headache"}],
                        },
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    fda_dir_v2 = tmp_path / "raw_openfda_v2"
    fda_dir_v2.mkdir()
    (fda_dir_v2 / "page_0001.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "safetyreportid": "REP-100",
                        "safetyreportversion": "2",
                        "receivedate": "20250201",
                        "serious": "1",
                        "occurcountry": "US",
                        "patient": {
                            "drug": [
                                {
                                    "medicinalproduct": "IBUPROFEN",
                                    "drugcharacterization": "1",
                                }
                            ],
                            "reaction": [{"reactionmeddrapt": "Nausea"}],
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    with Session(engine) as session:
        rx_run = run_rxnorm_etl(
            session,
            entry=rxnorm_entry,
            raw_run_dir=rx_dir,
            etl_run_id="rxnorm_etl_1",
        )
        assert rx_run.validated_count == 1

        run_v1 = run_openfda_etl(
            session,
            entry=openfda_entry,
            raw_run_dir=fda_dir_v1,
            etl_run_id="openfda_etl_1",
        )
        assert run_v1.raw_count == 2
        assert run_v1.processed_count == 1
        assert run_v1.validated_count == 1
        assert run_v1.rejected_count == 1
        assert run_v1.parameters["reconciles"] is True
        assert run_v1.parameters["drug_mapping_coverage"] == 1.0

        # Re-loading exact same v1 raw folder under a new run_id must be idempotent.
        run_v1_repeat = run_openfda_etl(
            session,
            entry=openfda_entry,
            raw_run_dir=fda_dir_v1,
            etl_run_id="openfda_etl_1_repeat",
        )
        assert run_v1_repeat.validated_count == 0
        assert run_v1_repeat.parameters["already_loaded_count"] == 1

        # Loading v2 of REP-100 must mark v1 is_latest_version=False and link parent_report_id.
        run_v2 = run_openfda_etl(
            session,
            entry=openfda_entry,
            raw_run_dir=fda_dir_v2,
            etl_run_id="openfda_etl_2",
        )
        assert run_v2.validated_count == 1
        assert run_v2.superseded_count == 1
        session.commit()

        v1_row = session.scalar(
            select(SafetyReport).where(
                SafetyReport.external_report_id == "REP-100",
                SafetyReport.report_version == 1,
            )
        )
        v2_row = session.scalar(
            select(SafetyReport).where(
                SafetyReport.external_report_id == "REP-100",
                SafetyReport.report_version == 2,
            )
        )
        assert v1_row is not None and v2_row is not None
        assert v1_row.is_latest_version is False
        assert v2_row.is_latest_version is True
        assert v2_row.parent_report_id == v1_row.id

        med_count = session.scalar(select(func.count(Medicine.id)))
        ae_count = session.scalar(select(func.count(AdverseEvent.id)))
        drug_links = session.scalars(select(SafetyReportDrug)).all()
        assert med_count == 1
        assert ae_count == 1
        assert all(link.medicine_id is not None for link in drug_links)

    engine.dispose()
