import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SubjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be blank")
        return v


class SubjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    description: str | None
    created_at: datetime


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    subject_id: uuid.UUID | None
    filename: str
    file_type: str
    file_size: int
    status: str
    error_message: str | None
    page_count: int | None
    created_at: datetime
    processed_at: datetime | None


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    subject_id: uuid.UUID | None = None
    chapter_id: uuid.UUID | None = None
    document_id: uuid.UUID | None = None
    top_k: int = Field(default=6, ge=1, le=20)


class SearchResult(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    page_number: int | None
    heading: str | None
    content: str
    score: float


class SearchResponse(BaseModel):
    results: list[SearchResult]
