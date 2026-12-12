import hashlib
import io
import re

import pymupdf
from docx import Document as DocxDocument

from app.core.config import get_settings
from app.services.embeddings import EmbeddingProvider


class FakeEmbedder(EmbeddingProvider):
    """MOCKED embedder for unit tests: deterministic bag-of-words hashing into 768 dims.
    Shared words => higher cosine similarity, so retrieval ordering is meaningful,
    but this is NOT a real model and must never be reported as an AI integration test."""

    dimension = 768
    fail = False

    def embed(self, texts):
        from app.services.embeddings import EmbeddingError
        if self.fail:
            raise EmbeddingError("Ollama is unavailable (simulated)")
        out = []
        for t in texts:
            v = [0.0] * self.dimension
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dimension] += 1.0
            norm = sum(x * x for x in v) ** 0.5 or 1.0
            out.append([x / norm for x in v])
        return out


def make_pdf(pages: list[str], toc: list | None = None) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 780), text, fontsize=11)
    if toc:
        doc.set_toc(toc)
    data = doc.tobytes()
    doc.close()
    return data


def make_blank_pdf() -> bytes:
    doc = pymupdf.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


def make_docx(sections: list[tuple[str, str]]) -> bytes:
    d = DocxDocument()
    for heading, body in sections:
        d.add_heading(heading, level=1)
        d.add_paragraph(body)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
