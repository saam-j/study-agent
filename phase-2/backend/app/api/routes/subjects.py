import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Subject, User
from app.schemas.library import SubjectCreate, SubjectRead

router = APIRouter(prefix="/subjects", tags=["subjects"])


@router.post("", response_model=SubjectRead, status_code=status.HTTP_201_CREATED)
def create_subject(payload: SubjectCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    subject = Subject(user_id=user.id, name=payload.name, description=payload.description)
    db.add(subject)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have a subject with that name")
    return subject


@router.get("", response_model=list[SubjectRead])
def list_subjects(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(select(Subject).where(Subject.user_id == user.id).order_by(Subject.created_at)).all()


@router.delete("/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subject(subject_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    subject = db.scalar(select(Subject).where(Subject.id == subject_id, Subject.user_id == user.id))
    if subject is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Subject not found")
    db.delete(subject)  # documents keep existing (subject_id -> NULL)
    db.commit()
