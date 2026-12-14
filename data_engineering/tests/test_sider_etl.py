"""Tests for SIDER parser and idempotent curated interaction ETL."""

from __future__ import annotations

import gzip
import sys
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models import Base, Interaction  # noqa: E402

from data_engineering.catalogue import load_dataset_catalogue  # noqa: E402
from data_engineering.pipelines.sider_etl import run_sider_etl  # noqa: E402

CATALOGUE_PATH = REPO_ROOT / "datasets" / "dataset_catalogue.json"


def test_sider_etl_parses_gz_and_is_idempotent(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw_sider"
    raw_dir.mkdir()
    (raw_dir / "drug_names.tsv").write_text("CID100003672\tIbuprofen\n", encoding="utf-8")

    se_lines = "\n".join(
        [
            "CID100003672\tCID000003672\tC0038358\tPT\tC0038358\tGastric ulcer",
            "CID100003672\tCID000003672\tC0038358\tLLT\tC0038358\tStomach ulcer",
            "CID100003672\tCID000003672\tC0027497\tPT\tC0027497\tNausea",
        ]
    )
    with gzip.open(raw_dir / "meddra_all_se.tsv.gz", "wt", encoding="utf-8") as fh:
        fh.write(se_lines)

    engine = create_engine(f"sqlite:///{(tmp_path / 'sider.db').as_posix()}")
    Base.metadata.create_all(engine)
    entry = load_dataset_catalogue(CATALOGUE_PATH).get_entry("sider")

    with Session(engine) as session:
        run1 = run_sider_etl(session, entry=entry, raw_run_dir=raw_dir, etl_run_id="sider_1")
        run2 = run_sider_etl(session, entry=entry, raw_run_dir=raw_dir, etl_run_id="sider_2")
        session.commit()

        assert run1.validated_count == 2
        assert run2.validated_count == 0
        assert session.scalar(select(func.count(Interaction.id))) == 2
        first = session.scalar(select(Interaction))
        assert first is not None and first.is_nlp_candidate is False

    engine.dispose()
