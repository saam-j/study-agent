"""User-isolated semantic (+ optional keyword) retrieval over document chunks."""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Document, DocumentChunk

RRF_K = 60


@dataclass
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    page_number: int | None
    heading: str | None
    content: str
    score: float


def _base_query(user_id, subject_id, chapter_id, document_id):
    q = (
        select(DocumentChunk, Document.filename)
        .join(Document, Document.id == DocumentChunk.document_id)
        # Isolation is enforced on BOTH the chunk and its document.
        .where(DocumentChunk.user_id == user_id, Document.user_id == user_id)
        .where(Document.status == "completed", DocumentChunk.embedding.is_not(None))
    )
    if subject_id:
        q = q.where(Document.subject_id == subject_id)
    if chapter_id:
        q = q.where(Document.chapter_id == chapter_id)
    if document_id:
        q = q.where(Document.id == document_id)
    return q


def search_chunks(
    db: Session, *, user_id: uuid.UUID, query_embedding: list[float], query_text: str | None = None,
    top_k: int = 6, subject_id: uuid.UUID | None = None, chapter_id: uuid.UUID | None = None,
    document_id: uuid.UUID | None = None, hybrid: bool = True,
) -> list[RetrievedChunk]:
    pool = max(top_k * 4, 20)

    dist = DocumentChunk.embedding.cosine_distance(query_embedding)
    sem_rows = db.execute(
        _base_query(user_id, subject_id, chapter_id, document_id)
        .add_columns(dist.label("dist")).order_by(dist).limit(pool)
    ).all()
    semantic = [(row[0], row[1], 1 - float(row[2])) for row in sem_rows]

    keyword: list[tuple[DocumentChunk, str]] = []
    if hybrid and query_text and query_text.strip():
        tsq = func.websearch_to_tsquery("english", query_text)
        tsv = func.to_tsvector("english", DocumentChunk.content)
        kw_rows = db.execute(
            _base_query(user_id, subject_id, chapter_id, document_id)
            .where(tsv.op("@@")(tsq)).order_by(func.ts_rank(tsv, tsq).desc()).limit(pool)
        ).all()
        keyword = [(r[0], r[1]) for r in kw_rows]

    if not keyword:  # pure semantic: report cosine similarity as score
        return [
            RetrievedChunk(c.id, c.document_id, name, c.page_number, c.heading, c.content, round(sim, 4))
            for c, name, sim in semantic[:top_k]
        ]

    # Reciprocal rank fusion of the two rankings.
    fused: dict[uuid.UUID, float] = {}
    info: dict[uuid.UUID, tuple[DocumentChunk, str]] = {}
    for rank, (c, name, _s) in enumerate(semantic):
        fused[c.id] = fused.get(c.id, 0) + 1 / (RRF_K + rank + 1)
        info[c.id] = (c, name)
    for rank, (c, name) in enumerate(keyword):
        fused[c.id] = fused.get(c.id, 0) + 1 / (RRF_K + rank + 1)
        info[c.id] = (c, name)
    ordered = sorted(fused, key=lambda k: fused[k], reverse=True)[:top_k]
    return [
        RetrievedChunk(cid, info[cid][0].document_id, info[cid][1], info[cid][0].page_number,
                       info[cid][0].heading, info[cid][0].content, round(fused[cid], 4))
        for cid in ordered
    ]
