"""Standardized medicine and adverse-event terminology ORM models."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDPrimaryKeyMixin, utc_now


class Medicine(UUIDPrimaryKeyMixin, Base):
    """Canonical medicine concept."""

    __tablename__ = "medicines"

    preferred_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_key: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
    )
    rxcui: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True, index=True)
    tty: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_generic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    normalized_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    evidence_source_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("evidence_sources.id", ondelete="SET NULL"),
        nullable=True,
    )


class DrugIngredient(UUIDPrimaryKeyMixin, Base):
    """Active ingredient associated with a medicine."""

    __tablename__ = "drug_ingredients"
    __table_args__ = (
        UniqueConstraint("medicine_id", "ingredient_name", name="uq_medicine_ingredient"),
    )

    medicine_id: Mapped[UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ingredient_name: Mapped[str] = mapped_column(String(255), nullable=False)
    ingredient_rxcui: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    strength_info: Mapped[str | None] = mapped_column(String(128), nullable=True)


class DrugIdentifier(UUIDPrimaryKeyMixin, Base):
    """External cross-walk identifier for a medicine (RxCUI, NDC, UNII, PubChem, ChEMBL)."""

    __tablename__ = "drug_identifiers"
    __table_args__ = (
        UniqueConstraint("medicine_id", "id_type", "id_value", name="uq_drug_identifier"),
    )

    medicine_id: Mapped[UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    id_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    id_value: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    source_name: Mapped[str] = mapped_column(String(128), nullable=False)


class AdverseEvent(UUIDPrimaryKeyMixin, Base):
    """Normalized adverse-event / reaction concept."""

    __tablename__ = "adverse_events"

    preferred_term: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_key: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
    )
    meddra_pt_code: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    soc_term: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_vocabulary: Mapped[str] = mapped_column(String(64), nullable=False, default="openfda_pt")
