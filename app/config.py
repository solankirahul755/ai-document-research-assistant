"""Central configuration for the AI Document Research Assistant.

All paths are resolved from the project root so the app behaves the same no
matter which directory uvicorn is started from.
"""

import os
from pathlib import Path

from dotenv import load_dotenv


# =========================================================
# PATHS
# =========================================================

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent

UPLOAD_DIR = APP_DIR / "uploads"
CHROMA_DIR = APP_DIR / "chroma_db"
DB_PATH = APP_DIR / "chat_history.db"
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# load_dotenv with an explicit path works from any working directory.
load_dotenv(PROJECT_ROOT / ".env")


# =========================================================
# DATABASE
# =========================================================

DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"


# =========================================================
# LLM
# =========================================================

GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()

# The primary model. Older names are kept as automatic fallbacks because
# Gemini retires model ids from time to time.
GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "gemini-3.6-flash").strip()

GEMINI_FALLBACK_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
]

MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", "14000"))


# =========================================================
# UPLOADS
# =========================================================

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
MAX_FILES_PER_UPLOAD = int(os.getenv("MAX_FILES_PER_UPLOAD", "10"))

MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf"}


# =========================================================
# EMBEDDINGS
# =========================================================

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

# Bumped whenever the way we build vectors changes. The startup migration
# re-embeds an existing Chroma collection when this does not match.
EMBEDDING_VERSION = "onnx-all-MiniLM-L6-v2-normalized-v1"


# =========================================================
# CORS
# =========================================================

_default_origins = (
    "http://localhost:5173,"
    "http://127.0.0.1:5173,"
    "http://localhost:4173,"
    "http://127.0.0.1:4173"
)

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", _default_origins).split(",")
    if origin.strip()
]
