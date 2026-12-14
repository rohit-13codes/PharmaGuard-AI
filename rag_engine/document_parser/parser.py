"""Validated PDF/TXT/Markdown document parsing preserving page provenance."""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "text/plain",
    "text/markdown",
    "application/octet-stream",  # tolerated only when extension + magic bytes match
}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024


@dataclass(frozen=True)
class ParsedPage:
    """Extracted text for a single document page."""

    page_number: int
    text: str


@dataclass(frozen=True)
class ParsedDocument:
    """Validated parsed document with page provenance and SHA-256."""

    file_name: str
    mime_type: str
    sha256: str
    size_bytes: int
    pages: list[ParsedPage]


def sanitize_filename(raw_name: str) -> str:
    """Strip directory traversal components and unsafe characters."""
    base = Path(raw_name).name.strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "document.txt"


def conservative_clean(text: str) -> str:
    """Normalize line endings and excessive spacing while preserving numbers & citations."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", normalized)
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def validate_and_parse_document(
    *,
    filename: str,
    content_type: str | None,
    payload: bytes,
) -> ParsedDocument:
    """Validate extension, size, MIME/magic bytes, and extract page-level text."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file extension '{ext}'. Allowed: .pdf, .txt, .md")

    size_bytes = len(payload)
    if size_bytes == 0:
        raise ValueError("Uploaded file is empty.")
    if size_bytes > MAX_UPLOAD_BYTES:
        raise ValueError(f"File exceeds maximum allowed size of {MAX_UPLOAD_BYTES} bytes.")

    mime = (content_type or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIME_TYPES:
        raise ValueError(f"Unsupported MIME type: {mime}")

    sha256 = hashlib.sha256(payload).hexdigest()
    pages: list[ParsedPage] = []

    if ext == ".pdf":
        if not payload.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF header magic bytes.")
        reader = PdfReader(io.BytesIO(payload))
        for idx, page in enumerate(reader.pages, start=1):
            extracted = conservative_clean(page.extract_text() or "")
            if extracted:
                pages.append(ParsedPage(page_number=idx, text=extracted))
        if not pages:
            raise ValueError("No extractable text found in PDF document.")
        resolved_mime = "application/pdf"
    else:
        try:
            decoded = payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Text/Markdown files must be valid UTF-8.") from exc
        raw_pages = [conservative_clean(p) for p in decoded.split("\f")]
        non_empty_pages = [p for p in raw_pages if p]
        if not non_empty_pages:
            raise ValueError("Document contains no readable text.")
        for idx, page_text in enumerate(non_empty_pages, start=1):
            pages.append(ParsedPage(page_number=idx, text=page_text))
        resolved_mime = "text/markdown" if ext == ".md" else "text/plain"

    return ParsedDocument(
        file_name=safe_name,
        mime_type=resolved_mime,
        sha256=sha256,
        size_bytes=size_bytes,
        pages=pages,
    )
