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

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )

    file_path = UPLOAD_DIR / file.filename

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # 1. Extract text
    extracted_text = extract_text_from_pdf(str(file_path))

    # 2. Split text into chunks
    chunks = split_text_into_chunks(extracted_text)

    # 3. Generate embeddings
    embeddings = generate_embeddings(chunks)

    # 4. Store in ChromaDB
    stored_chunks = store_embeddings(
        chunks,
        embeddings,
        file.filename
    )

    return {
        "message": "PDF processed and stored successfully",
        "filename": file.filename,
        "text_length": len(extracted_text),
        "total_chunks": len(chunks),
        "embedding_dimension": len(embeddings[0]) if len(embeddings) > 0 else 0,
        "stored_chunks": stored_chunks
    }