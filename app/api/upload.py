import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import (
    MAX_FILES_PER_UPLOAD,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_MB,
    UPLOAD_DIR,
)
from app.database import get_db
from app.document_service import (
    index_pdf,
    resolve_upload_path,
    sanitize_filename,
    upsert_document,
)
from app.vector_store import get_document_chunk_count


router = APIRouter()
logger = logging.getLogger(__name__)


async def _save_upload(upload: UploadFile, destination: Path) -> int:
    """Stream an upload to disk while enforcing the size limit."""

    size = 0

    with destination.open("wb") as buffer:
        while True:
            chunk = await upload.read(1024 * 1024)

            if not chunk:
                break

            size += len(chunk)

            if size > MAX_UPLOAD_BYTES:
                buffer.close()
                destination.unlink(missing_ok=True)
                raise ValueError(
                    f"'{upload.filename}' is larger than the "
                    f"{MAX_UPLOAD_MB} MB limit."
                )

            buffer.write(chunk)

    return size


def _validate_upload(upload: UploadFile):
    if not upload.filename:
        raise ValueError("A file is missing its name.")

    if Path(upload.filename).suffix.lower() != ".pdf":
        raise ValueError(
            f"'{upload.filename}' is not a PDF. Only .pdf files are allowed."
        )


@router.post("/upload")
async def upload_documents(
    files: list[UploadFile] | None = File(default=None),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    """Upload one or many PDFs.

    Accepts the modern ``files`` field (multiple) and the old single ``file``
    field so existing clients keep working.
    """

    uploads = list(files or [])

    if file is not None:
        uploads.append(file)

    if not uploads:
        raise HTTPException(
            status_code=400,
            detail="No files were provided.",
        )

    if len(uploads) > MAX_FILES_PER_UPLOAD:
        raise HTTPException(
            status_code=400,
            detail=(
                f"You can upload at most {MAX_FILES_PER_UPLOAD} PDFs at once."
            ),
        )

    results = []

    for upload in uploads:
        original_name = upload.filename or "document.pdf"

        try:
            _validate_upload(upload)

            filename = sanitize_filename(original_name)
            destination = resolve_upload_path(filename)

            if destination.exists():
                if get_document_chunk_count(filename) > 0:
                    results.append({
                        "filename": filename,
                        "status": "skipped",
                        "message": "Already uploaded and indexed.",
                        "pages": 0,
                        "chunks": 0,
                    })
                    continue

                # The file is on disk but was never indexed (a previous
                # failed upload). Re-index it instead of blocking the user.
                logger.info("Re-indexing existing file %s", filename)

                stats = index_pdf(destination, filename)
                size_bytes = destination.stat().st_size
            else:
                size_bytes = await _save_upload(upload, destination)

                try:
                    stats = index_pdf(destination, filename)
                except Exception:
                    destination.unlink(missing_ok=True)
                    raise

            upsert_document(
                db=db,
                filename=filename,
                pages=stats["pages"],
                chunks=stats["chunks"],
                size_bytes=size_bytes,
                status="indexed",
            )

            results.append({
                "filename": filename,
                "status": "indexed",
                "message": "Processed and stored successfully.",
                "pages": stats["pages"],
                "chunks": stats["chunks"],
                "embedding_dimension": stats["embedding_dimension"],
            })

        except ValueError as exc:
            upsert_document(
                db=db,
                filename=sanitize_filename(original_name),
                status="failed",
                error=str(exc),
            )
            results.append({
                "filename": original_name,
                "status": "failed",
                "message": str(exc),
                "pages": 0,
                "chunks": 0,
            })

        except Exception as exc:
            logger.exception("Upload failed for %s", original_name)

            upsert_document(
                db=db,
                filename=sanitize_filename(original_name),
                status="failed",
                error=str(exc),
            )
            results.append({
                "filename": original_name,
                "status": "failed",
                "message": f"Processing failed: {exc}",
                "pages": 0,
                "chunks": 0,
            })

        finally:
            await upload.close()

    indexed = [item for item in results if item["status"] == "indexed"]
    skipped = [item for item in results if item["status"] == "skipped"]
    failed = [item for item in results if item["status"] == "failed"]

    if not indexed and not skipped:
        # Every file failed: surface the first real reason.
        raise HTTPException(
            status_code=400,
            detail=failed[0]["message"] if failed else "Upload failed.",
        )

    return {
        "message": (
            f"{len(indexed)} PDF(s) indexed, "
            f"{len(skipped)} skipped, {len(failed)} failed."
        ),
        "results": results,
        "documents": [item["filename"] for item in indexed],
        "total_pages": sum(item["pages"] for item in indexed),
        "total_chunks": sum(item["chunks"] for item in indexed),
        "upload_dir": str(UPLOAD_DIR),
    }
