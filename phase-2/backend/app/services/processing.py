"""Document processing workflow: Extract -> Clean -> Chunk -> Embed -> Store -> Completed."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import Document, DocumentChunk
from app.services import embeddings
from app.services.chunking import chunk_blocks
from app.services.embeddings import EmbeddingError
from app.services.extraction import ExtractionError, extract

logger = logging.getLogger(__name__)


def process_document(document_id: uuid.UUID) -> None:
    """Runs in a background task with its own DB session. Never raises."""
    s = get_settings()
    db = SessionLocal()
    try:
        doc = db.get(Document, document_id)
        if doc is None:
            return
        doc.status, doc.error_message = "processing", None
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))  # safe retry
        db.commit()

        try:
            extracted = extract(Path(doc.storage_path), doc.file_type)
            chunks = chunk_blocks(extracted.blocks, s.chunk_target_tokens, s.chunk_overlap_tokens)
            if not chunks:
                raise ExtractionError("Document produced no text chunks")
            provider = embeddings.get_embedding_provider()
            vectors = provider.embed([c.content for c in chunks])
            if len(vectors) != len(chunks):
                raise EmbeddingError("Embedding count did not match chunk count")

            db.add_all(
                DocumentChunk(
                    document_id=doc.id, user_id=doc.user_id, chunk_index=c.index, content=c.content,
                    page_number=c.page_number, heading=c.heading, token_count=c.token_count, embedding=v,
                )
                for c, v in zip(chunks, vectors)
            )
            doc.page_count = extracted.page_count
            doc.doc_metadata = extracted.metadata
            doc.status = "completed"
            doc.processed_at = datetime.now(timezone.utc)
            db.commit()
            logger.info("document %s processed: %d chunks", doc.id, len(chunks))
        except (ExtractionError, EmbeddingError) as exc:
            db.rollback()
            _fail(db, document_id, str(exc))
        except Exception:  # noqa: BLE001
            logger.exception("unexpected error processing document %s", document_id)
            db.rollback()
            _fail(db, document_id, "Unexpected error while processing the document")
    finally:
        db.close()


def _fail(db, document_id: uuid.UUID, message: str) -> None:
    logger.warning("document %s failed: %s", document_id, message)
    doc = db.get(Document, document_id)
    if doc:
        doc.status, doc.error_message = "failed", message[:1000]
        db.commit()
