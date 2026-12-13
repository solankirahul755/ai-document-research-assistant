import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.documents import router as documents_router
from app.api.search import router as search_router
from app.api.upload import router as upload_router
from app.api.voice import router as voice_router
from app.config import CORS_ORIGINS, FRONTEND_DIST
from app.database import init_db
from app.llm_service import get_llm_status
from app.vector_store import get_collection_count, ensure_index_version


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()

    try:
        reindexed = ensure_index_version()
        logger.info("Vector index ready (migrated=%s)", reindexed)
    except Exception:
        # A broken embedding backend must not stop the API from booting; the
        # health endpoint reports the state instead.
        logger.exception("Could not verify the vector index")

    yield


app = FastAPI(
    title="AI Document Research Assistant",
    description=(
        "Multi-document RAG assistant: upload several PDFs, ask questions "
        "and get grounded answers with page citations."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url.path)

    return JSONResponse(
        status_code=500,
        content={
            "detail": "Something went wrong while processing the request.",
            "error": str(exc),
        },
    )


@app.get("/")
def home():
    index_file = FRONTEND_DIST / "index.html"

    if index_file.exists():
        return FileResponse(index_file)

    return {
        "message": "AI Document Research Assistant API is running",
        "version": "2.0.0",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health():
    try:
        chunks = get_collection_count()
        vector_store_ok = True
        error = None
    except Exception as exc:
        chunks = 0
        vector_store_ok = False
        error = str(exc)

    llm = get_llm_status()

    return {
        "status": "ok" if vector_store_ok else "degraded",
        "vector_store": {
            "ok": vector_store_ok,
            "chunks": chunks,
            "error": error,
        },
        "llm": {
            "model": llm["model"],
            "configured": llm["configured"],
        },
    }


# =========================================================
# API ROUTES
# =========================================================

app.include_router(upload_router, prefix="/api")
app.include_router(search_router, prefix="/api")
app.include_router(documents_router, prefix="/api")
app.include_router(voice_router, prefix="/api")


# =========================================================
# OPTIONAL: SERVE THE BUILT REACT APP
# =========================================================

if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"

    if assets_dir.exists():
        app.mount(
            "/assets",
            StaticFiles(directory=assets_dir),
            name="frontend-assets",
        )

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon():
        return FileResponse(FRONTEND_DIST / "favicon.svg")

    @app.get("/icons.svg", include_in_schema=False)
    def icons():
        return FileResponse(FRONTEND_DIST / "icons.svg")
