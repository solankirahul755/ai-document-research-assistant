from fastapi import APIRouter, UploadFile, File, HTTPException
from pathlib import Path
import shutil

from app.pdf_processor import extract_text_from_pdf
from app.chunker import split_text_into_chunks
from app.embeddings import generate_embeddings
from app.vector_store import store_embeddings



router = APIRouter()

UPLOAD_DIR = Path("app/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):

    # 1. Check file type
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )

    file_path = UPLOAD_DIR / file.filename

    # 2. Check duplicate PDF
    if file_path.exists():
        raise HTTPException(
            status_code=409,
            detail=f"PDF '{file.filename}' is already uploaded"
        )

    # 3. Save PDF
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # 4. Extract text page by page
    pages = extract_text_from_pdf(str(file_path))

    # 5. Split pages into chunks
    chunks = split_text_into_chunks(pages)

    # 6. Extract only chunk text for embeddings
    chunk_texts = [
        chunk["text"]
        for chunk in chunks
    ]

    # 7. Generate embeddings
    embeddings = generate_embeddings(chunk_texts)

    # 8. Store chunks + page metadata in ChromaDB
    stored_chunks = store_embeddings(
        chunks,
        embeddings,
        file.filename
    )

    return {
        "message": "PDF processed and stored successfully",
        "filename": file.filename,
        "total_pages": len(pages),
        "total_chunks": len(chunks),
        "embedding_dimension": (
            len(embeddings[0])
            if len(embeddings) > 0
            else 0
        ),
        "stored_chunks": stored_chunks
    }