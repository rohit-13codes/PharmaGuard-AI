"""Export all SQLAlchemy ORM models so Alembic metadata discovers every table."""

from app.models.auth import AuditLog, RevokedToken, Role, User, UserRole
from app.models.base import Base
from app.models.nlp import NlpExtraction
from app.models.pharmacovigilance import (
    SafetyReport,
    SafetyReportDrug,
    SafetyReportOutcome,
    SafetyReportReaction,
    SafetySignal,
)
from app.models.provenance import AnalysisRun, EvidenceSource, PipelineRun
from app.models.research import (
    ClinicalTrial,
    Document,
    DocumentChunk,
    Embedding,
    Interaction,
    Publication,
    ResearchQuery,
)
from app.models.terminology import AdverseEvent, DrugIdentifier, DrugIngredient, Medicine

__all__ = [
    "AdverseEvent",
    "AnalysisRun",
    "AuditLog",
    "Base",
    "ClinicalTrial",
    "Document",
    "DocumentChunk",
    "DrugIdentifier",
    "DrugIngredient",
    "Embedding",
    "EvidenceSource",
    "Interaction",
    "Medicine",
    "NlpExtraction",
    "PipelineRun",
    "Publication",
    "ResearchQuery",
    "RevokedToken",
    "Role",
    "SafetyReport",
    "SafetyReportDrug",
    "SafetyReportOutcome",
    "SafetyReportReaction",
    "SafetySignal",
    "User",
    "UserRole",
]
