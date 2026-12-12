import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models import Document, Subject, User
from app.schemas.library import DocumentRead, SearchRequest, SearchResponse, SearchResult
from app.services import embeddings
from app.services.embeddings import EmbeddingError
from app.services.processing import process_document
from app.services.retrieval import search_chunks
from app.services.uploads import file_type_for, safe_display_name, save_upload

logger = logging.getLogger(__name__)
router = APIRouter(tags=["documents"])


def _own_document(db: Session, user: User, document_id: uuid.UUID) -> Document:
    doc = db.scalar(select(Document).where(Document.id == document_id, Document.user_id == user.id))
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")  # 404, never 403: don't leak existence
    return doc


@router.post("/documents", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED)
def upload_document(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    subject_id: uuid.UUID | None = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    file_type_for(safe_display_name(file.filename))  # fail fast on extension
    if subject_id and not db.scalar(select(Subject.id).where(Subject.id == subject_id, Subject.user_id == user.id)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Subject not found")

    doc_id = uuid.uuid4()
    path, file_type, size, sha = save_upload(file, user.id, doc_id)

    if db.scalar(select(Document.id).where(Document.user_id == user.id, Document.content_hash == sha)):
        path.unlink(missing_ok=True)
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already uploaded this file")

    doc = Document(
        id=doc_id, user_id=user.id, subject_id=subject_id, filename=safe_display_name(file.filename),
        file_type=file_type, file_size=size, content_hash=sha, storage_path=str(path), status="pending",
    )
    db.add(doc)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        path.unlink(missing_ok=True)
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already uploaded this file")
    background.add_task(process_document, doc.id)
    return doc


@router.get("/documents", response_model=list[DocumentRead])
def list_documents(subject_id: uuid.UUID | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc())
    if subject_id:
        q = q.where(Document.subject_id == subject_id)
    return db.scalars(q).all()


@router.get("/documents/{document_id}", response_model=DocumentRead)
def get_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _own_document(db, user, document_id)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    doc = _own_document(db, user, document_id)
    path = Path(doc.storage_path)
    db.delete(doc)  # chunks cascade
    db.commit()
    path.unlink(missing_ok=True)


@router.post("/documents/{document_id}/retry", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED)
def retry_document(document_id: uuid.UUID, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    doc = _own_document(db, user, document_id)
    if doc.status not in ("failed", "pending"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Only failed documents can be retried (status: {doc.status})")
    if not Path(doc.storage_path).exists():
        raise HTTPException(status.HTTP_410_GONE, "The stored file is missing; please upload it again")
    doc.status, doc.error_message = "pending", None
    db.commit()
    background.add_task(process_document, doc.id)
    return doc


@router.post("/search", response_model=SearchResponse)
def search(payload: SearchRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = get_settings()
    try:
        vec = embeddings.get_embedding_provider().embed_one(payload.query)
    except EmbeddingError as exc:
        logger.warning("search embedding failed: %s", exc)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))
    results = search_chunks(
        db, user_id=user.id, query_embedding=vec, query_text=payload.query, top_k=payload.top_k,
        subject_id=payload.subject_id, chapter_id=payload.chapter_id, document_id=payload.document_id,
        hybrid=s.hybrid_search,
    )
    return SearchResponse(results=[SearchResult(**r.__dict__) for r in results])
