import logging
import math
import re

from app.embeddings import generate_embeddings
from app.vector_store import collection


logger = logging.getLogger(__name__)

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "on", "for", "with", "and", "or", "but", "if",
    "what", "which", "who", "whom", "whose", "when", "where", "why",
    "how", "does", "do", "did", "can", "could", "should", "would",
    "please", "tell", "me", "about", "from", "by", "as", "at", "it",
    "this", "that", "these", "those", "there", "their", "them", "then",
    "also", "give", "explain", "describe", "define", "write", "show",
}

_FOLLOW_UP_PATTERN = re.compile(
    r"^(it|this|that|these|those|they|them)\b|"
    r"\b(explain|describe|summarize|summarise|elaborate)\s+"
    r"(it|this|that|these|those|them)\b|"
    r"\b(explain\s+more|more\s+(detail|details)|continue|go\s+on)\b|"
    r"\b(give|show)\s+(me\s+)?(an?|another)\s+example\b|"
    r"\b(example|examples)\s*(please|pls)?\s*\??$|"
    r"^(why|how)\??$",
    re.IGNORECASE,
)

_FORMULA_HINTS = ("formula", "formulas", "equation", "derive", "derivation")


def _keywords(text: str):
    return {
        word
        for word in re.findall(r"[a-zA-Z0-9]+", text.lower())
        if len(word) > 2 and word not in _STOPWORDS
    }


def build_search_query(query: str, history=None) -> str:
    """Expand follow-up questions so retrieval still finds the right chunks.

    ``history`` is the stored chat history (a list of dicts with role/content).
    """

    search_query = query.strip()

    if not search_query:
        return search_query

    if history and _FOLLOW_UP_PATTERN.search(search_query):
        last_user_question = ""

        for message in reversed(history):
            if message.get("role") == "user":
                content = (message.get("content") or "").strip()

                if content and content != search_query:
                    last_user_question = content
                    break

        if last_user_question:
            search_query = f"{last_user_question} {search_query}"

    lowered = search_query.lower()

    if any(hint in lowered for hint in _FORMULA_HINTS):
        search_query = (
            f"{search_query} formula equation definition meaning "
            "steps example"
        )

    return search_query


def _empty_result():
    return {
        "documents": [[]],
        "metadatas": [[]],
        "distances": [[]],
    }


def _query(embedding, n_results, where=None):
    kwargs = {
        "query_embeddings": embedding,
        "n_results": max(1, int(n_results)),
        "include": ["documents", "metadatas", "distances"],
    }

    if where:
        kwargs["where"] = where

    return collection.query(**kwargs)


def _normalise_filenames(filename, filenames):
    if filenames is not None:
        # An explicitly empty selection means "no documents" rather than
        # silently searching everything.
        return [name for name in filenames if name]

    if filename:
        return [filename]

    return None


def _pick_balanced(candidates, targets, top_k):
    """Round-robin across documents so no PDF is silently ignored."""

    if not candidates:
        return []

    groups = {}

    for item in sorted(candidates, key=lambda entry: entry["distance"]):
        name = item["metadata"].get("filename") or "Unknown document"
        groups.setdefault(name, []).append(item)

    order = [name for name in (targets or []) if name in groups]

    for name in groups:
        if name not in order:
            order.append(name)

    selected = []
    seen = set()

    # First pass: one chunk from every document.
    for name in order:
        group = groups.get(name) or []

        if group:
            item = group.pop(0)
            key = item["id"]

            if key not in seen:
                seen.add(key)
                selected.append(item)

    if len(selected) >= top_k:
        return selected[:top_k]

    # Second pass: fill the remaining slots by best distance.
    remaining = sorted(
        (item for group in groups.values() for item in group),
        key=lambda entry: entry["distance"],
    )

    for item in remaining:
        if len(selected) >= top_k:
            break

        if item["id"] in seen:
            continue

        seen.add(item["id"])
        selected.append(item)

    selected.sort(key=lambda entry: entry["distance"])

    return selected[:top_k]


def search_documents(
    query: str,
    top_k: int = 3,
    filename: str | None = None,
    filenames: list[str] | None = None,
):
    """Search relevant chunks, optionally across several documents."""

    if not query or not query.strip():
        return _empty_result()

    targets = _normalise_filenames(filename, filenames)

    if targets is not None and not targets:
        return _empty_result()

    if collection.count() == 0:
        return _empty_result()

    search_query = build_search_query(query)

    query_embedding = generate_embeddings([search_query])[0].tolist()

    candidates = []
    seen_ids = set()

    if targets:
        # Query every selected document separately. This guarantees each PDF
        # contributes context instead of one large document dominating.
        per_document = max(
            2,
            min(8, math.ceil(top_k / len(targets)) + 2),
        )

        for target in targets:
            try:
                available = len(
                    collection.get(
                        where={"filename": target},
                        include=[],
                    ).get("ids") or []
                )
            except Exception:
                available = 0

            if available == 0:
                logger.warning("Document not indexed: %s", target)
                continue

            result = _query(
                embedding=[query_embedding],
                n_results=min(per_document, available),
                where={"filename": target},
            )

            for chunk_id, document, metadata, distance in zip(
                result.get("ids", [[]])[0],
                result.get("documents", [[]])[0],
                result.get("metadatas", [[]])[0],
                result.get("distances", [[]])[0],
            ):
                if not document or chunk_id in seen_ids:
                    continue

                seen_ids.add(chunk_id)
                candidates.append({
                    "id": chunk_id,
                    "document": document,
                    "metadata": metadata or {},
                    "distance": float(distance),
                })

    else:
        result = _query(
            embedding=[query_embedding],
            n_results=max(top_k * 4, 12),
        )

        for chunk_id, document, metadata, distance in zip(
            result.get("ids", [[]])[0],
            result.get("documents", [[]])[0],
            result.get("metadatas", [[]])[0],
            result.get("distances", [[]])[0],
        ):
            if not document:
                continue

            candidates.append({
                "id": chunk_id,
                "document": document,
                "metadata": metadata or {},
                "distance": float(distance),
            })

    selected = _pick_balanced(candidates, targets, top_k)

    logger.info(
        "Search: %r | docs=%s | candidates=%s | selected=%s",
        query,
        targets or "all",
        len(candidates),
        len(selected),
    )

    return {
        "documents": [[item["document"] for item in selected]],
        "metadatas": [[item["metadata"] for item in selected]],
        "distances": [[item["distance"] for item in selected]],
    }
