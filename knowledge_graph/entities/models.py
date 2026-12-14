"""Typed node, edge, and subgraph models matching PG-DOC-08 (§9.3)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

NodeType = Literal[
    "Medicine",
    "Ingredient",
    "AdverseEvent",
    "Publication",
    "ClinicalTrial",
    "EvidenceSource",
    "Document",
]

EdgeType = Literal[
    "HAS_INGREDIENT",
    "HAS_REPORTED_REACTION",
    "DISCUSSES",
    "STUDIED_IN",
    "HAS_DOCUMENTED_INTERACTION",
    "SUPPORTED_BY",
]

EvidenceCategory = Literal[
    "terminology_reference",
    "spontaneous_report",
    "statistical_signal",
    "curated_reference",
    "clinical_trial",
    "literature",
    "nlp_candidate",
]


class GraphNode(BaseModel):
    """Typed knowledge graph node."""

    id: str
    node_type: NodeType
    label: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    """Provenance-tagged directed knowledge graph edge."""

    id: str
    source: str
    target: str
    edge_type: EdgeType
    evidence_type: EvidenceCategory
    source_version: str | None = None
    review_status: str = "curated"
    is_nlp_candidate: bool = False
    implies_causality: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class KnowledgeGraphSubgraph(BaseModel):
    """Subgraph response with nodes, edges, counts, and safety caveats."""

    center_node_id: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    counts_by_edge_type: dict[str, int]
    caveats: list[str]
