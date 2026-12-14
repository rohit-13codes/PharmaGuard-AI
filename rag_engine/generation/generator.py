"""Evidence-constrained answer synthesis with strict citation resolution & abstention."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from rag_engine.retrieval.retriever import RetrievedPassage, tokenize_keywords

AI_ASSISTANT_DISCLAIMER = (
    "AI-generated research assistance grounded only in uploaded/authorized sources. "
    "Not patient-specific medical advice; verify original primary documents."
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class PassageCitation:
    """Verified citation resolving directly to an ingested chunk and page."""

    citation_index: int
    document_id: UUID
    document_title: str
    file_name: str
    chunk_id: UUID
    chunk_index: int
    page_number: int
    score: float
    excerpt: str
    document_created_at: datetime | None = None


@dataclass(frozen=True)
class GroundedAnswer:
    """Grounded RAG answer with verified citations and abstention flag."""

    answer: str
    abstained: bool
    citations: list[PassageCitation] = field(default_factory=list)
    disclaimer: str = AI_ASSISTANT_DISCLAIMER
    limitations: list[str] = field(default_factory=list)


class GroundedAnswerGenerator:
    """Synthesizes answers strictly from retrieved passages with zero fabricated claims."""

    def __init__(self, *, min_confidence_score: float = 0.22) -> None:
        self.min_confidence_score = min_confidence_score

    def generate(
        self,
        *,
        query: str,
        passages: list[RetrievedPassage],
        max_citations: int = 3,
    ) -> GroundedAnswer:
        """Build citation-backed summary or abstain when evidence is insufficient."""
        query_tokens = set(tokenize_keywords(query))
        relevant = [
            p
            for p in passages
            if p.combined_score >= self.min_confidence_score
            and (not query_tokens or p.keyword_score > 0.0)
        ][:max_citations]

        if not relevant:
            return GroundedAnswer(
                answer=(
                    "Insufficient evidence in the accessible authorized documents to "
                    "answer this question reliably. Upload or select relevant source "
                    "documents and try a more specific research query."
                ),
                abstained=True,
                citations=[],
                limitations=[
                    "No retrieved passage met the minimum lexical and semantic relevance threshold."
                ],
            )

        citations: list[PassageCitation] = []
        finding_lines: list[str] = []

        for idx, passage in enumerate(relevant, start=1):
            sentences = _SENTENCE_SPLIT_RE.split(passage.content_text)
            best_sentence = max(
                sentences,
                key=lambda s: len(query_tokens & set(tokenize_keywords(s))),
                default=passage.content_text[:240],
            ).strip()
            if not best_sentence or best_sentence == "[redacted untrusted directive]":
                best_sentence = passage.content_text[:240].strip()

            citations.append(
                PassageCitation(
                    citation_index=idx,
                    document_id=passage.document_id,
                    document_title=passage.document_title,
                    file_name=passage.file_name,
                    chunk_id=passage.chunk_id,
                    chunk_index=passage.chunk_index,
                    page_number=passage.page_number,
                    score=passage.combined_score,
                    excerpt=best_sentence[:360],
                    document_created_at=passage.document_created_at,
                )
            )
            finding_lines.append(
                f"[{idx}] ({passage.document_title}, p. {passage.page_number}): {best_sentence}"
            )

        # Verify every citation index in the answer resolves to our verified citation list.
        valid_indices = {c.citation_index for c in citations}
        answer_text = "Direct Source Findings:\n" + "\n".join(finding_lines)
        referenced = {int(num) for num in re.findall(r"\[(\d+)\]", answer_text)}
        if not referenced.issubset(valid_indices):
            raise RuntimeError("Citation integrity verification failed.")

        return GroundedAnswer(
            answer=answer_text,
            abstained=False,
            citations=citations,
            limitations=[
                "Summary reflects only the retrieved passages from authorized documents.",
                "Review the linked page passages directly before drawing research conclusions.",
            ],
        )
