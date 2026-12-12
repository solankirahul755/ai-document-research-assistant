import hashlib
import logging

import chromadb

from app.config import CHROMA_DIR, EMBEDDING_MODEL_NAME, EMBEDDING_VERSION
from app.embeddings import generate_embeddings


logger = logging.getLogger(__name__)

client = chromadb.PersistentClient(path=str(CHROMA_DIR))

collection = client.get_or_create_collection(name="documents")


def _chunk_id(filename: str, chunk: dict, position: int) -> str:
    raw = (
        f"{filename}|{chunk.get('page', 0)}|"
        f"{chunk.get('chunk_index', 0)}|{position}|"
        f"{chunk.get('text', '')[:120]}"
    )

    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def store_embeddings(chunks, embeddings, filename):
    """Replace all chunks for ``filename`` with the supplied chunks."""

    # Re-uploading a file must not duplicate or collide with old vectors.
    delete_document(filename)

    if not chunks:
        return 0

    if hasattr(embeddings, "tolist"):
        embeddings = embeddings.tolist()

    ids = [
        _chunk_id(filename, chunk, position)
        for position, chunk in enumerate(chunks)
    ]

    collection.add(
        ids=ids,
        documents=[chunk["text"] for chunk in chunks],
        embeddings=embeddings,
        metadatas=[
            {
                "filename": filename,
                "page": int(chunk.get("page", 0) or 0),
                "chunk_index": int(chunk.get("chunk_index", 0) or 0),
            }
            for chunk in chunks
        ],
    )

    return len(chunks)


def delete_document(filename: str):
    collection.delete(where={"filename": filename})


def get_document_chunk_count(filename: str) -> int:
    result = collection.get(
        where={"filename": filename},
        include=["metadatas"],
    )

    return len(result.get("ids") or [])


def get_indexed_filenames():
    result = collection.get(include=["metadatas"])

    filenames = set()

    for metadata in result.get("metadatas") or []:
        if metadata and metadata.get("filename"):
            filenames.add(metadata["filename"])

    return filenames


def get_collection_count() -> int:
    return collection.count()


def ensure_index_version(force: bool = False):
    """One-time migration that re-embeds an older collection.

    The original project stored unnormalised sentence-transformer vectors but
    queried with normalised vectors. Re-embedding everything once makes the
    index consistent and also switches it to the ONNX backend.
    """

    metadata = dict(collection.metadata or {})

    if not force and metadata.get("embedding_version") == EMBEDDING_VERSION:
        return False

    total = collection.count()

    if total == 0:
        collection.modify(
            metadata={
                **metadata,
                "embedding_version": EMBEDDING_VERSION,
                "embedding_model": EMBEDDING_MODEL_NAME,
            }
        )
        return False

    logger.info("Re-indexing %s existing chunks with %s", total, EMBEDDING_VERSION)

    result = collection.get(include=["documents", "metadatas"])

    ids = result.get("ids") or []
    documents = result.get("documents") or []

    if not ids:
        return False

    batch_size = 64

    for start in range(0, len(ids), batch_size):
        batch_ids = ids[start:start + batch_size]
        batch_documents = documents[start:start + batch_size]

        batch_embeddings = generate_embeddings(batch_documents)

        collection.update(
            ids=batch_ids,
            embeddings=batch_embeddings.tolist(),
        )

    collection.modify(
        metadata={
            **metadata,
            "embedding_version": EMBEDDING_VERSION,
            "embedding_model": EMBEDDING_MODEL_NAME,
        }
    )

    logger.info("Re-indexed %s chunks", len(ids))

    return True
