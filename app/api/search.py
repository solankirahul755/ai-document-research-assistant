import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.chat_memory import (
    add_message,
    clear_chat_history,
    get_chat_history,
    get_sessions,
)
from app.database import get_db
from app.llm_service import generate_answer_with_meta, get_llm_status
from app.retriever import build_search_query, search_documents
from app.text_utils import clean_extracted_text
from app.vector_store import get_indexed_filenames


router = APIRouter()
logger = logging.getLogger(__name__)


ASK_MESSAGES = {
    "en": {
        "not_indexed": (
            "The selected document has not been indexed yet. "
            "Try re-uploading it or click Re-index in the document panel."
        ),
        "no_documents": "No documents are indexed yet. Upload one or more PDFs first.",
        "not_found": (
            "I could not find the answer in the uploaded document. "
            "Try rephrasing the question or selecting more documents."
        ),
    },
    "gu": {
        "not_indexed": (
            "પસંદ કરેલો દસ્તાવેજ હજી ઇન્ડેક્સ થયો નથી. તેને ફરી અપલોડ કરો "
            "અથવા દસ્તાવેજ પેનલમાં ફરી ઇન્ડેક્સ કરો."
        ),
        "no_documents": "હજી કોઈ દસ્તાવેજ ઇન્ડેક્સ થયા નથી. પહેલાં એક અથવા વધુ PDF અપલોડ કરો.",
        "not_found": (
            "અપલોડ કરેલા દસ્તાવેજમાં જવાબ મળ્યો નથી. પ્રશ્ન બીજી રીતે પૂછો "
            "અથવા વધુ દસ્તાવેજ પસંદ કરો."
        ),
    },
    "hi": {
        "not_indexed": (
            "चुना गया दस्तावेज़ अभी इंडेक्स नहीं हुआ है। इसे फिर अपलोड करें "
            "या दस्तावेज़ पैनल में फिर से इंडेक्स करें।"
        ),
        "no_documents": "अभी कोई दस्तावेज़ इंडेक्स नहीं हुआ है। पहले एक या अधिक PDF अपलोड करें।",
        "not_found": (
            "अपलोड किए गए दस्तावेज़ में जवाब नहीं मिला। सवाल दूसरे तरीके से पूछें "
            "या और दस्तावेज़ चुनें।"
        ),
    },
}


# =========================================================
# REQUEST MODELS
# =========================================================

class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=6, ge=1, le=15)
    filename: str | None = None
    filenames: list[str] | None = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    response_language: Literal["en", "gu", "hi"] = "en"
    top_k: int = Field(default=6, ge=1, le=15)
    filename: str | None = None
    filenames: list[str] | None = None
    session_id: str = Field(default="default", min_length=1, max_length=120)


# =========================================================
# HELPERS
# =========================================================

def resolve_requested_documents(request):
    """Return (documents, label).

    ``documents`` is None when every indexed PDF should be searched, a list
    when a specific selection was made, or an empty list when the caller
    explicitly selected nothing.
    """

    if request.filenames is not None:
        selected = [name for name in request.filenames if name]
        return selected, "selection"

    if request.filename:
        return [request.filename], "single"

    return None, "all"


def build_context(documents, metadatas):
    parts = []

    for document, metadata in zip(documents, metadatas):
        filename = (metadata or {}).get("filename", "Unknown document")
        page = (metadata or {}).get("page", "Unknown")

        parts.append(
            f"Document: {filename}\n"
            f"Page: {page}\n"
            f"Content:\n{clean_extracted_text(document)}"
        )

    return "\n\n---\n\n".join(parts)


def build_history_text(history):
    lines = []

    for message in history[-8:]:
        content = (message.get("content") or "").strip()

        if content:
            lines.append(f"{message.get('role', 'user')}: {content}")

    return "\n".join(lines)


def build_sources(metadatas):
    sources = []
    seen = set()

    for metadata in metadatas:
        metadata = metadata or {}
        filename = metadata.get("filename")
        page = metadata.get("page")

        if not filename:
            continue

        key = (filename, page)

        if key in seen:
            continue

        seen.add(key)
        sources.append({"filename": filename, "page": page})

    sources.sort(key=lambda item: (item["filename"], item["page"] or 0))

    return sources


def _format_selection(targets):
    if targets is None:
        return None

    return ", ".join(targets)


# =========================================================
# SEARCH (debug / preview)
# =========================================================

@router.post("/search")
async def search_document(request: SearchRequest):
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    results = search_documents(
        query=request.query,
        top_k=request.top_k,
        filename=request.filename,
        filenames=request.filenames,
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
                "filename": (metadata or {}).get("filename"),
                "page": (metadata or {}).get("page"),
                "distance": distance,
                "relevance": round(max(0.0, 1 - distance / 2), 3),
            }
            for document, metadata, distance
            in zip(documents, metadatas, distances)
        ],
    }


# =========================================================
# ASK
# =========================================================

@router.post("/ask")
async def ask_question(
    request: AskRequest,
    db: Session = Depends(get_db),
):
    question = request.question.strip()

    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    targets, scope = resolve_requested_documents(request)

    if targets is not None and not targets:
        raise HTTPException(
            status_code=400,
            detail="Select at least one document to ask a question.",
        )

    indexed = get_indexed_filenames()

    if targets is not None:
        missing = [name for name in targets if name not in indexed]

        if missing:
            logger.warning("Requested documents are not indexed: %s", missing)

        targets = [name for name in targets if name in indexed]

        if not targets:
            answer = ASK_MESSAGES[request.response_language]["not_indexed"]

            add_message(db, request.session_id, "user", question)
            add_message(db, request.session_id, "assistant", answer)

            return {
                "question": question,
                "answer": answer,
                "sources": [],
                "session_id": request.session_id,
                "filenames": request.filenames,
                "filename": request.filename,
                "documents_used": [],
                "chunks_used": 0,
                "ai_mode": "none",
                "model": None,
            }

    if not indexed:
        answer = ASK_MESSAGES[request.response_language]["no_documents"]

        add_message(db, request.session_id, "user", question)
        add_message(db, request.session_id, "assistant", answer)

        return {
            "question": question,
            "answer": answer,
            "sources": [],
            "session_id": request.session_id,
            "filenames": request.filenames,
            "filename": request.filename,
            "documents_used": [],
            "chunks_used": 0,
            "ai_mode": "none",
            "model": None,
        }

    history = get_chat_history(db, request.session_id)

    search_query = build_search_query(question, history)

    results = search_documents(
        query=search_query,
        top_k=request.top_k,
        filenames=targets,
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]

    stored_filename = _format_selection(targets)

    if not documents:
        add_message(
            db, request.session_id, "user", question, stored_filename
        )
        add_message(
            db, request.session_id, "assistant",
            ASK_MESSAGES[request.response_language]["not_found"],
            stored_filename,
        )

        return {
            "question": question,
            "answer": ASK_MESSAGES[request.response_language]["not_found"],
            "sources": [],
            "session_id": request.session_id,
            "filenames": request.filenames,
            "filename": request.filename,
            "documents_used": targets or sorted(indexed),
            "chunks_used": 0,
            "ai_mode": "none",
            "model": None,
        }

    context = build_context(documents, metadatas)

    llm_result = generate_answer_with_meta(
        context=context,
        question=question,
        chat_history=build_history_text(history),
        document_names=targets or sorted(indexed),
        response_language=request.response_language,
    )

    answer = llm_result["answer"]

    add_message(db, request.session_id, "user", question, stored_filename)
    add_message(
        db, request.session_id, "assistant", answer, stored_filename
    )

    sources = build_sources(metadatas)

    return {
        "question": question,
        "answer": answer,
        "sources": sources,
        "session_id": request.session_id,
        "filename": request.filename,
        "filenames": request.filenames,
        "scope": scope,
        "documents_used": sorted({
            (metadata or {}).get("filename")
            for metadata in metadatas
            if (metadata or {}).get("filename")
        }),
        "chunks_used": len(documents),
        "ai_mode": llm_result["mode"],
        "model": llm_result["model"],
    }


# =========================================================
# HISTORY
# =========================================================

@router.get("/history/{session_id}")
async def get_history(session_id: str, db: Session = Depends(get_db)):
    return {
        "session_id": session_id,
        "messages": get_chat_history(db, session_id),
    }


@router.delete("/history/{session_id}")
async def delete_history(session_id: str, db: Session = Depends(get_db)):
    deleted = clear_chat_history(db, session_id)

    return {
        "message": "Chat history cleared.",
        "session_id": session_id,
        "deleted": deleted,
    }


@router.get("/sessions")
async def list_sessions(db: Session = Depends(get_db)):
    return {"sessions": get_sessions(db)}


@router.get("/llm/status")
async def llm_status():
    return get_llm_status()
