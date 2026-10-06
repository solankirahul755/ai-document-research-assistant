from fastapi import APIRouter, HTTPException
from pathlib import Path

from app.vector_store import delete_document


router = APIRouter()

UPLOAD_DIR = Path("app/uploads")


@router.get("/documents")
async def get_documents():

    documents = []

    for file in UPLOAD_DIR.iterdir():

        if file.is_file() and file.suffix.lower() == ".pdf":
            documents.append({
                "filename": file.name
            })

    return {
        "documents": documents
    }


@router.delete("/documents/{filename}")
async def remove_document(filename: str):

    file_path = UPLOAD_DIR / filename

    # Check if PDF exists
    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Document '{filename}' not found"
        )

    # Delete vectors from ChromaDB
    delete_document(filename)

    # Delete PDF file
    file_path.unlink()

    return {
        "message": "Document deleted successfully",
        "filename": filename
    }