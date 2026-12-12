"""Embedding backend.

Primary: Chroma's bundled ONNX build of all-MiniLM-L6-v2 (no PyTorch needed).
Fallback: sentence-transformers, used only if ONNX cannot load.

Both produce 384-dimensional vectors for the same model, so an existing
collection keeps working after the backend switch.
"""

import logging

import numpy as np

from app.config import EMBEDDING_MODEL_NAME


logger = logging.getLogger(__name__)

_embedder = None
_backend_name = "not-loaded"


def _load_embedder():
    global _embedder, _backend_name

    if _embedder is not None:
        return _embedder

    # ---- ONNX (preferred: small, fast, no torch) ----
    try:
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

        function = ONNXMiniLM_L6_V2()
        function(["warm up"])

        _embedder = function
        _backend_name = "onnx"

        logger.info("Embedding backend: chromadb ONNX %s", EMBEDDING_MODEL_NAME)
        return _embedder

    except Exception as exc:
        logger.warning("ONNX embedding backend unavailable: %s", exc)

    # ---- sentence-transformers fallback ----
    try:
        from sentence_transformers import SentenceTransformer

        _embedder = SentenceTransformer(EMBEDDING_MODEL_NAME)
        _backend_name = "sentence-transformers"

        logger.info(
            "Embedding backend: sentence-transformers %s",
            EMBEDDING_MODEL_NAME,
        )
        return _embedder

    except Exception as exc:
        logger.error("No embedding backend available: %s", exc)
        raise RuntimeError(
            "No embedding backend is available. Install chromadb or "
            "sentence-transformers."
        ) from exc


def get_backend_name() -> str:
    _load_embedder()
    return _backend_name


def generate_embeddings(texts, normalize: bool = True):
    """Return a float32 numpy array of embeddings for ``texts``."""

    texts = [str(text) for text in texts]

    if not texts:
        return np.zeros((0, 384), dtype="float32")

    embedder = _load_embedder()

    if _backend_name == "onnx":
        vectors = np.asarray(embedder(texts), dtype="float32")
    else:
        vectors = np.asarray(
            embedder.encode(
                texts,
                normalize_embeddings=normalize,
                convert_to_numpy=True,
                show_progress_bar=False,
            ),
            dtype="float32",
        )

    if normalize and len(vectors):
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        vectors = vectors / norms

    return vectors
