"""Shared document indexing helpers.

Used by both the upload endpoint and the re-index endpoint so the PDF →
chunks → embeddings → Chroma pipeline exists in exactly one place.
"""

import logging
import re
from pathlib import Path

from sqlalchemy.orm import Session

from app.chunker import split_text_into_chunks
from app.config import UPLOAD_DIR
from app.embeddings import generate_embeddings
from app.models import Document
from app.pdf_processor import extract_text_from_pdf
from app.vector_store import delete_document, store_embeddings


logger = logging.getLogger(__name__)

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(filename: str) -> str:
    """Strip paths and unsafe characters from an uploaded file name."""

    name = Path(filename or "").name.strip()
    name = _INVALID_FILENAME_CHARS.sub("_", name)
    name = re.sub(r"\s+", " ", name).strip(" .")

    if not name:
        name = "document.pdf"

    if not name.lower().endswith(".pdf"):
        name += ".pdf"

    # Keep well below common filesystem limits while leaving room for ".pdf".
    if len(name) > 160:
        name = name[:150].rstrip(" .") + ".pdf"

    return name


def resolve_upload_path(filename: str) -> Path:
    """Return a path inside the upload directory, never outside it."""

    safe_name = sanitize_filename(filename)
    path = (UPLOAD_DIR / safe_name).resolve()

    if path.parent != UPLOAD_DIR.resolve():
        raise ValueError("Invalid file name")

    return path


def index_pdf(file_path: Path, filename: str) -> dict:
    """Extract, chunk, embed and store one PDF. Returns indexing stats."""

    pages = extract_text_from_pdf(str(file_path))

    if not pages:
        raise ValueError(
            "No readable text was found. This looks like a scanned PDF — "
            "please upload a text-based PDF."
        )

    chunks = split_text_into_chunks(pages)

    if not chunks:
        raise ValueError("The PDF did not produce any usable text chunks.")

    embeddings = generate_embeddings([chunk["text"] for chunk in chunks])

    stored_chunks = store_embeddings(chunks, embeddings, filename)

    logger.info(
        "Indexed %s: %s pages, %s chunks",
        filename,
        len(pages),
        stored_chunks,
    )

    return {
        "pages": len(pages),
        "chunks": stored_chunks,
        "embedding_dimension": (
            int(embeddings.shape[1]) if getattr(embeddings, "shape", None) else 0
        ),
    }


def upsert_document(
    db: Session,
    filename: str,
    pages: int = 0,
    chunks: int = 0,
    size_bytes: int = 0,
    status: str = "indexed",
    error: str | None = None,
):
    document = (
        db.query(Document)
        .filter(Document.filename == filename)
        .first()
    )

    if document is None:
        document = Document(filename=filename)
        db.add(document)

    document.pages = pages
    document.chunks = chunks
    document.size_bytes = size_bytes
    document.status = status
    document.error = error

    db.commit()
    db.refresh(document)

    return document


def remove_document_record(db: Session, filename: str, delete_file: bool = True):
    delete_document(filename)

    if delete_file:
        path = resolve_upload_path(filename)

        if path.exists():
            path.unlink()

    document = (
        db.query(Document)
        .filter(Document.filename == filename)
        .first()
    )

    if document is not None:
        db.delete(document)
        db.commit()


def document_to_dict(document: Document) -> dict:
    return {
        "filename": document.filename,
        "pages": document.pages or 0,
        "chunks": document.chunks or 0,
        "size_bytes": document.size_bytes or 0,
        "status": document.status,
        "error": document.error,
        "uploaded_at": (
            document.uploaded_at.isoformat() if document.uploaded_at else None
        ),
    }
