from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.retriever import search_documents
from app.llm_service import generate_answer
from app.chat_memory import get_chat_history, add_message
from app.database import SessionLocal


router = APIRouter()


# =========================================================
# DATABASE SESSION
# =========================================================

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# =========================================================
# SEARCH REQUEST
# =========================================================

class SearchRequest(BaseModel):
    query: str
    top_k: int = 6
    filename: str | None = None
    filenames: list[str] | None = None


# =========================================================
# SEARCH DOCUMENT
# =========================================================

@router.post("/search")
async def search_document(request: SearchRequest):

    if not request.query.strip():
        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty"
        )

    results = search_documents(
        query=request.query,
        top_k=request.top_k,
        filename=request.filename,
        filenames=request.filenames
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    return {
        "query": request.query,
        "filename": request.filename,
        "filenames": request.filenames,
        "results": [
            {
                "text": document,
                "filename": metadata.get("filename"),
                "page": metadata.get("page"),
                "distance": distance
            }
            for document, metadata, distance
            in zip(documents, metadatas, distances)
        ]
    }


# =========================================================
# ASK REQUEST
# =========================================================

class AskRequest(BaseModel):
    question: str
    top_k: int = 3

    # Existing single-document support
    filename: str | None = None

    # NEW: multiple-document support
    filenames: list[str] | None = None

    session_id: str = "default"


# =========================================================
# ASK QUESTION
# =========================================================

@router.post("/ask")
async def ask_question(
    request: AskRequest,
    db: Session = Depends(get_db)
):

    # -----------------------------------------------------
    # VALIDATE QUESTION
    # -----------------------------------------------------

    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )


    # -----------------------------------------------------
    # GET PREVIOUS CHAT HISTORY
    # -----------------------------------------------------

    chat_history = get_chat_history(
        db,
        request.session_id
    )


    # -----------------------------------------------------
    # BUILD SEARCH QUERY USING HISTORY
    # -----------------------------------------------------

    search_query = request.question


    # -----------------------------------------------------
    # SEARCH DOCUMENTS
    # -----------------------------------------------------

    results = search_documents(
        query=search_query,
        top_k=request.top_k,
        filename=request.filename,
        filenames=request.filenames
    )


    documents = results.get(
        "documents",
        [[]]
    )[0]

    metadatas = results.get(
        "metadatas",
        [[]]
    )[0]


    # -----------------------------------------------------
    # NO DOCUMENT RESULT
    # -----------------------------------------------------

    if not documents:

        answer = (
            "I could not find the answer "
            "in the selected uploaded documents."
        )

        add_message(
            db,
            request.session_id,
            "user",
            request.question,
            request.filename
        )

        add_message(
            db,
            request.session_id,
            "assistant",
            answer,
            request.filename
        )

        return {
            "question": request.question,
            "filename": request.filename,
            "filenames": request.filenames,
            "session_id": request.session_id,
            "answer": answer,
            "sources": []
        }


    # -----------------------------------------------------
    # CREATE DOCUMENT CONTEXT
    # -----------------------------------------------------

    context_parts = []

    for document, metadata in zip(
        documents,
        metadatas
    ):

        filename = metadata.get(
            "filename",
            "Unknown document"
        )

        page = metadata.get(
            "page",
            "Unknown"
        )

        context_parts.append(
            f"Document: {filename}\n"
            f"Page: {page}\n"
            f"Content:\n{document}"
        )


    context = "\n\n---\n\n".join(
        context_parts
    )


    # -----------------------------------------------------
    # CREATE CHAT HISTORY TEXT FOR GEMINI
    # -----------------------------------------------------

    history_text = ""

    for message in chat_history[-8:]:

        role = message.get(
            "role",
            "user"
        )

        content = message.get(
            "content",
            ""
        ).strip()

        if content:

            history_text += (
                f"{role}: {content}\n"
            )


    # -----------------------------------------------------
    # GENERATE AI ANSWER
    # -----------------------------------------------------

    answer = generate_answer(
        context=context,
        question=request.question,
        chat_history=history_text
    )


    # -----------------------------------------------------
    # SAVE USER MESSAGE
    # -----------------------------------------------------

    add_message(
        db,
        request.session_id,
        "user",
        request.question,
        request.filename
    )


    # -----------------------------------------------------
    # SAVE AI RESPONSE
    # -----------------------------------------------------

    add_message(
        db,
        request.session_id,
        "assistant",
        answer,
        request.filename
    )


    # -----------------------------------------------------
    # CREATE UNIQUE SOURCES
    # -----------------------------------------------------

    sources = []

    seen_sources = set()

    for metadata in metadatas:

        filename = metadata.get(
            "filename"
        )

        page = metadata.get(
            "page"
        )

        if filename:

            source_key = (
                filename,
                page
            )

            if source_key not in seen_sources:

                seen_sources.add(
                    source_key
                )

                sources.append(
                    {
                        "filename": filename,
                        "page": page
                    }
                )


    # -----------------------------------------------------
    # FINAL RESPONSE
    # -----------------------------------------------------

    return {
        "question": request.question,
        "filename": request.filename,
        "filenames": request.filenames,
        "session_id": request.session_id,
        "answer": answer,
        "sources": sources
    }