"""Page- and heading-preserving document chunker."""

from __future__ import annotations

import re
from dataclasses import dataclass

from rag_engine.document_parser.parser import ParsedDocument

_HEADING_RE = re.compile(r"^(?:#{1,4}\s+.+|[A-Z][A-Z0-9\s\-:]{4,60})$")


@dataclass(frozen=True)
class TextChunk:
    """Chunk preserving exact page provenance and character offsets."""

    chunk_index: int
    page_number: int
    section_heading: str | None
    content_text: str
    char_start: int
    char_end: int
    token_count: int


def chunk_document(
    doc: ParsedDocument,
    *,
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[TextChunk]:
    """Split parsed document pages into overlapping chunks with page provenance."""
    if max_chars <= overlap_chars:
        raise ValueError("max_chars must be greater than overlap_chars.")

    chunks: list[TextChunk] = []
    chunk_idx = 0
    current_heading: str | None = None

    for page in doc.pages:
        text = page.text
        lines = text.splitlines()
        for line in lines[:3]:
            if _HEADING_RE.match(line.strip()):
                current_heading = line.strip().lstrip("# ").strip()
                break

        pos = 0
        text_len = len(text)
        while pos < text_len:
            end = min(text_len, pos + max_chars)
            if end < text_len:
                split_at = text.rfind(" ", pos + max_chars // 2, end)
                if split_at > pos:
                    end = split_at
            snippet = text[pos:end].strip()
            if snippet:
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_idx,
                        page_number=page.page_number,
                        section_heading=current_heading,
                        content_text=snippet,
                        char_start=pos,
                        char_end=end,
                        token_count=len(snippet.split()),
                    )
                )
                chunk_idx += 1

            if end >= text_len:
                break
            pos = max(pos + 1, end - overlap_chars)

    return chunks
