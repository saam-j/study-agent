"""Upload validation and local storage."""
from __future__ import annotations

import hashlib
import uuid
import zipfile
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

ALLOWED = {".pdf": "pdf", ".docx": "docx"}
_CHUNK = 1024 * 1024


def _bad(code: int, msg: str) -> HTTPException:
    return HTTPException(code, msg)


def safe_display_name(name: str | None) -> str:
    base = Path((name or "").replace("\\", "/")).name.strip()
    return base[:500] or "untitled"


def file_type_for(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED:
        raise _bad(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF and DOCX files are supported")
    return ALLOWED[ext]


def _check_magic(path: Path, file_type: str) -> None:
    with open(path, "rb") as f:
        head = f.read(8)
    if file_type == "pdf" and not head.startswith(b"%PDF-"):
        raise _bad(status.HTTP_400_BAD_REQUEST, "File is not a valid PDF")
    if file_type == "docx":
        if not head.startswith(b"PK") or not zipfile.is_zipfile(path):
            raise _bad(status.HTTP_400_BAD_REQUEST, "File is not a valid DOCX")
        with zipfile.ZipFile(path) as z:
            if "word/document.xml" not in z.namelist():
                raise _bad(status.HTTP_400_BAD_REQUEST, "File is not a valid DOCX")


def save_upload(upload: UploadFile, user_id: uuid.UUID, doc_id: uuid.UUID) -> tuple[Path, str, int, str]:
    """Stream to disk with a size cap. Returns (path, file_type, size, sha256). Cleans up on failure."""
    s = get_settings()
    display = safe_display_name(upload.filename)
    file_type = file_type_for(display)
    max_bytes = s.max_upload_mb * 1024 * 1024

    user_dir = Path(s.upload_dir) / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    path = user_dir / f"{doc_id}.{file_type}"  # server-generated name: no path traversal possible

    sha, size = hashlib.sha256(), 0
    try:
        with open(path, "wb") as out:
            while chunk := upload.file.read(_CHUNK):
                size += len(chunk)
                if size > max_bytes:
                    raise _bad(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File exceeds the {s.max_upload_mb} MB limit")
                sha.update(chunk)
                out.write(chunk)
        if size == 0:
            raise _bad(status.HTTP_400_BAD_REQUEST, "The uploaded file is empty")
        _check_magic(path, file_type)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return path, file_type, size, sha.hexdigest()
