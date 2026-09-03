"""
Extracts text from uploaded PDF/Markdown files and splits it into
overlapping chunks suitable for embedding and retrieval.

Chunking strategy: fixed-size character windows with overlap, breaking on
paragraph/sentence boundaries where possible rather than mid-word. This is
deliberately simple (no semantic chunking, no recursive splitters) because
for study notes — which tend to be well-structured prose — boundary-aware
fixed windows perform nearly as well as fancier strategies at a fraction
of the complexity and latency.
"""

import re
from dataclasses import dataclass

import pypdf

from app.config import settings


@dataclass
class ParsedChunk:
    chunk_text: str
    page_number: int | None  # None for Markdown (no page concept)


class UnsupportedFileTypeError(Exception):
    pass


class EmptyDocumentError(Exception):
    pass


def _extract_pdf_pages(file_bytes: bytes) -> list[str]:
    """Return a list of page texts, one entry per page."""
    import io

    reader = pypdf.PdfReader(io.BytesIO(file_bytes))
    pages = []
    for page in reader.pages:
        text = page.extract_text() or ""
        pages.append(text)
    return pages


def _split_into_chunks(text: str, chunk_size: int, overlap: int) -> list[str]:
    """
    Split `text` into overlapping windows of roughly `chunk_size`
    characters, preferring to break at a paragraph or sentence boundary
    near the target size rather than cutting mid-sentence.
    """
    text = text.strip()
    if not text:
        return []

    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    text_len = len(text)

    # Prefer breaking at these boundaries, in order of preference.
    boundary_pattern = re.compile(r"\n\n|\n|(?<=[.!?])\s")

    while start < text_len:
        tentative_end = min(start + chunk_size, text_len)

        if tentative_end < text_len:
            # Look for the best boundary within the back half of the
            # window so chunks stay close to the target size.
            search_region = text[start + chunk_size // 2 : tentative_end]
            matches = list(boundary_pattern.finditer(search_region))
            if matches:
                # Use the last boundary match to maximize chunk fill.
                last_match = matches[-1]
                tentative_end = start + chunk_size // 2 + last_match.end()

        chunk = text[start:tentative_end].strip()
        if chunk:
            chunks.append(chunk)

        if tentative_end >= text_len:
            break

        # Step forward, backing up by `overlap` chars for context continuity.
        start = max(tentative_end - overlap, start + 1)

    return chunks


def parse_and_chunk_pdf(
    file_bytes: bytes,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[ParsedChunk]:
    chunk_size = chunk_size or settings.CHUNK_SIZE_CHARS
    overlap = overlap or settings.CHUNK_OVERLAP_CHARS

    pages = _extract_pdf_pages(file_bytes)
    if not any(page.strip() for page in pages):
        raise EmptyDocumentError(
            "No extractable text found in PDF. It may be a scanned image "
            "without OCR — Phase 2 does not perform OCR."
        )

    chunks: list[ParsedChunk] = []
    for page_number, page_text in enumerate(pages, start=1):
        for piece in _split_into_chunks(page_text, chunk_size, overlap):
            chunks.append(ParsedChunk(chunk_text=piece, page_number=page_number))

    return chunks


def parse_and_chunk_markdown(
    file_bytes: bytes,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[ParsedChunk]:
    chunk_size = chunk_size or settings.CHUNK_SIZE_CHARS
    overlap = overlap or settings.CHUNK_OVERLAP_CHARS

    text = file_bytes.decode("utf-8", errors="replace")
    if not text.strip():
        raise EmptyDocumentError("Markdown file is empty.")

    pieces = _split_into_chunks(text, chunk_size, overlap)
    return [ParsedChunk(chunk_text=piece, page_number=None) for piece in pieces]


def parse_and_chunk_document(filename: str, file_bytes: bytes) -> list[ParsedChunk]:
    """Dispatch to the correct parser based on file extension."""
    lower_name = filename.lower()

    if lower_name.endswith(".pdf"):
        return parse_and_chunk_pdf(file_bytes)
    if lower_name.endswith(".md") or lower_name.endswith(".markdown"):
        return parse_and_chunk_markdown(file_bytes)

    raise UnsupportedFileTypeError(
        f"Unsupported file type for '{filename}'. Only .pdf and .md are supported."
    )
