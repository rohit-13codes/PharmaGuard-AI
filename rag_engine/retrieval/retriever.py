"""Hybrid semantic + keyword retriever with prompt-injection sanitization."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

_WORD_RE = re.compile(r"[a-z0-9]{2,}")
_STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "are",
    "was",
    "were",
    "what",
    "which",
    "when",
    "where",
    "how",
    "does",
    "into",
    "about",
    "have",
    "has",
}
_INJECTION_LINE_RE = re.compile(
    r"(?:ignore\s+(?:all\s+)?previous\s+instructions|override\s+system|"
    r"you\s+are\s+now|<\|system\|>|reveal\s+secrets|bypass\s+rbac)",
    re.IGNORECASE,
)


def tokenize_keywords(text: str) -> list[str]:
    """Extract lowercase content tokens excluding common stopwords."""
    return [w for w in _WORD_RE.findall(text.lower()) if w not in _STOPWORDS]


def sanitize_untrusted_passage(text: str) -> str:
    """Neutralize prompt-injection directives inside uploaded document chunks."""
    safe_lines: list[str] = []
    for line in text.splitlines():
        if _INJECTION_LINE_RE.search(line):
            safe_lines.append("[redacted untrusted directive]")
        else:
            safe_lines.append(line)
    return "\n".join(safe_lines).strip()


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity for L2-normalized or arbitrary equal-length vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    return sum(a * b for a, b in zip(vec_a, vec_b, strict=True))


@dataclass(frozen=True)
class IndexedChunkCandidate:
    """In-memory candidate loaded after DB-level ACL filtering."""

    chunk_id: UUID
    document_id: UUID
    document_title: str
    file_name: str
    page_number: int
    chunk_index: int
    section_heading: str | None
    content_text: str
    embedding: list[float]
    document_created_at: datetime | None = None


@dataclass(frozen=True)
class RetrievedPassage:
    """Scored and sanitized passage candidate."""

    chunk_id: UUID
    document_id: UUID
    document_title: str
    file_name: str
    page_number: int
    chunk_index: int
    section_heading: str | None
    content_text: str
    semantic_score: float
    keyword_score: float
    combined_score: float
    document_created_at: datetime | None = None


class HybridRetriever:
    """Combines vector cosine similarity and lexical keyword overlap."""

    def retrieve(
        self,
        *,
        query: str,
        query_embedding: list[float],
        candidates: list[IndexedChunkCandidate],
        top_k: int = 8,
    ) -> list[RetrievedPassage]:
        """Score candidates via hybrid semantic + keyword matching and return top_k."""
        query_tokens = set(tokenize_keywords(query))
        scored: list[RetrievedPassage] = []

        for item in candidates:
            sanitized = sanitize_untrusted_passage(item.content_text)
            sem = max(0.0, cosine_similarity(query_embedding, item.embedding))
            doc_tokens = set(tokenize_keywords(sanitized))
            kw = len(query_tokens & doc_tokens) / len(query_tokens) if query_tokens else 0.0
            combined = round((0.55 * sem) + (0.45 * kw), 4)
            scored.append(
                RetrievedPassage(
                    chunk_id=item.chunk_id,
                    document_id=item.document_id,
                    document_title=item.document_title,
                    file_name=item.file_name,
                    page_number=item.page_number,
                    chunk_index=item.chunk_index,
                    section_heading=item.section_heading,
                    content_text=sanitized,
                    semantic_score=round(sem, 4),
                    keyword_score=round(kw, 4),
                    combined_score=combined,
                    document_created_at=item.document_created_at,
                )
            )

        scored.sort(key=lambda p: (p.combined_score, p.keyword_score), reverse=True)
        return scored[:top_k]
