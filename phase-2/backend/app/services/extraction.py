"""Text extraction from PDF and DOCX files, preserving page numbers and headings."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf  # PyMuPDF
from docx import Document as DocxDocument

logger = logging.getLogger(__name__)


class ExtractionError(Exception):
    """Raised when a document cannot be read or contains no extractable text."""


@dataclass
class Block:
    text: str
    page_number: int | None  # None when the page cannot be reliably determined (DOCX)
    heading: str | None = None


@dataclass
class ExtractedDocument:
    blocks: list[Block]
    page_count: int | None
    metadata: dict = field(default_factory=dict)


_WS = re.compile(r"[ \t]+")
_BLANKS = re.compile(r"\n{3,}")


def clean_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\u00ad", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # re-join words hyphenated across lines
    text = _WS.sub(" ", text)
    text = "\n".join(line.strip() for line in text.splitlines())
    return _BLANKS.sub("\n\n", text).strip()


def extract_pdf(path: Path) -> ExtractedDocument:
    try:
        doc = pymupdf.open(path)
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError("Could not open PDF (corrupt or not a valid PDF)") from exc
    try:
        if doc.needs_pass:
            raise ExtractionError("PDF is password protected")
        # Heading detection: use the table of contents when present.
        toc = doc.get_toc(simple=True)
        page_heading: dict[int, str] = {}
        for _level, title, page in toc:
            page_heading.setdefault(page, title.strip())

        blocks: list[Block] = []
        current_heading: str | None = None
        for i, page in enumerate(doc, start=1):
            if i in page_heading:
                current_heading = page_heading[i]
            text = clean_text(page.get_text("text"))
            if text:
                blocks.append(Block(text=text, page_number=i, heading=current_heading))
        meta = {k: v for k, v in (doc.metadata or {}).items() if v}
        page_count = doc.page_count
    finally:
        doc.close()
    if not blocks:
        raise ExtractionError("No extractable text found (the PDF may be scanned images)")
    return ExtractedDocument(blocks=blocks, page_count=page_count, metadata=meta)


def extract_docx(path: Path) -> ExtractedDocument:
    try:
        doc = DocxDocument(str(path))
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError("Could not open DOCX (corrupt or not a valid DOCX)") from exc

    blocks: list[Block] = []
    heading: str | None = None
    buf: list[str] = []

    def flush() -> None:
        text = clean_text("\n".join(buf))
        if text:
            blocks.append(Block(text=text, page_number=None, heading=heading))
        buf.clear()

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name or "") if para.style is not None else ""
        if style.lower().startswith("heading") or style.lower() == "title":
            flush()
            heading = text
            buf.append(text)
        else:
            buf.append(text)
    flush()
    # Tables are part of study material too.
    for table in doc.tables:
        rows = [" | ".join(c.text.strip() for c in row.cells) for row in table.rows]
        text = clean_text("\n".join(rows))
        if text:
            blocks.append(Block(text=text, page_number=None, heading=None))

    if not blocks:
        raise ExtractionError("No extractable text found in the DOCX")
    props = doc.core_properties
    meta = {k: v for k, v in {"title": props.title, "author": props.author}.items() if v}
    return ExtractedDocument(blocks=blocks, page_count=None, metadata=meta)


def extract(path: Path, file_type: str) -> ExtractedDocument:
    if file_type == "pdf":
        return extract_pdf(path)
    if file_type == "docx":
        return extract_docx(path)
    raise ExtractionError(f"Unsupported file type: {file_type}")
