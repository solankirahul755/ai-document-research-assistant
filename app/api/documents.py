import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import UPLOAD_DIR
from app.database import get_db
from app.document_service import (
    document_to_dict,
    index_pdf,
    remove_document_record,
    resolve_upload_path,
    sanitize_filename,
    upsert_document,
)
from app.models import Document
from app.vector_store import get_document_chunk_count


router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/documents")
async def get_documents(db: Session = Depends(get_db)):
    records = {
        document.filename: document
        for document in db.query(Document).all()
    }

    documents = []

    for file in sorted(UPLOAD_DIR.iterdir(), key=lambda path: path.name.lower()):
        if not file.is_file() or file.suffix.lower() != ".pdf":
            continue

        chunk_count = get_document_chunk_count(file.name)
        record = records.get(file.name)

        info = (
            document_to_dict(record)
            if record
            else {
                "filename": file.name,
                "pages": 0,
                "chunks": 0,
                "size_bytes": 0,
                "status": "not_indexed",
                "error": None,
                "uploaded_at": None,
            }
        )

        info.update({
            "filename": file.name,
            "size_bytes": file.stat().st_size,
            "chunks": chunk_count,
            "indexed": chunk_count > 0,
            "status": "indexed" if chunk_count > 0 else "not_indexed",
        })

        documents.append(info)

    return {
        "documents": documents,
        "total": len(documents),
        "indexed": sum(1 for item in documents if item["indexed"]),
    }


@router.post("/documents/{filename}/reindex")
async def reindex_document(filename: str, db: Session = Depends(get_db)):
    safe_name = sanitize_filename(filename)
    path = resolve_upload_path(safe_name)

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Document '{safe_name}' not found.",
        )

    try:
        stats = index_pdf(path, safe_name)
    except ValueError as exc:
        upsert_document(
            db=db,
            filename=safe_name,
            size_bytes=path.stat().st_size,
            status="failed",
            error=str(exc),
        )
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    upsert_document(
        db=db,
        filename=safe_name,
        pages=stats["pages"],
        chunks=stats["chunks"],
        size_bytes=path.stat().st_size,
        status="indexed",
    )

    return {
        "message": "Document re-indexed successfully.",
        "filename": safe_name,
        **stats,
    }


@router.delete("/documents/{filename}")
async def remove_document(filename: str, db: Session = Depends(get_db)):
    safe_name = sanitize_filename(filename)
    path = resolve_upload_path(safe_name)

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Document '{safe_name}' not found.",
        )

    remove_document_record(db, safe_name, delete_file=True)

    logger.info("Deleted document %s", safe_name)

    return {
        "message": "Document deleted successfully.",
        "filename": safe_name,
    }
