from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.retriever import search_documents
from app.llm_service import generate_answer


router = APIRouter()


# =========================
# SEARCH REQUEST
# =========================

class SearchRequest(BaseModel):
    query: str
    top_k: int = 3


@router.post("/search")
async def search_document(request: SearchRequest):

    if not request.query.strip():
        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty"
        )

    results = search_documents(
        request.query,
        request.top_k
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    return {
        "query": request.query,
        "results": [
            {
                "text": document,
                "filename": metadata.get("filename"),
                "distance": distance
            }
            for document, metadata, distance
            in zip(documents, metadatas, distances)
        ]
    }


# =========================
# ASK REQUEST
# =========================

class AskRequest(BaseModel):
    question: str
    top_k: int = 3


@router.post("/ask")
async def ask_question(request: AskRequest):

    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    # Search relevant document chunks
    results = search_documents(
        request.question,
        request.top_k
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]

    # If no relevant documents found
    if not documents:
        return {
            "question": request.question,
            "answer": "I could not find relevant information in the uploaded document.",
            "sources": []
        }

    # Combine retrieved chunks into context
    context = "\n\n---\n\n".join(documents)

    # Send context + question to Gemini
    answer = generate_answer(
        context=context,
        question=request.question
    )

    # Get source filenames
    sources = list({
        metadata.get("filename")
        for metadata in metadatas
        if metadata.get("filename")
    })

    return {
        "question": request.question,
        "answer": answer,
        "sources": sources
    }