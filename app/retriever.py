from app.embeddings import model
from app.vector_store import collection


def build_search_query(query: str) -> str:
    """
    Improve retrieval for formula/statistics questions.
    """

    query_lower = query.lower()

    # =====================================================
    # FORMULA QUERY EXPANSION
    # =====================================================

    if "mode" in query_lower and (
        "formula" in query_lower
        or "formulas" in query_lower
        or "how to find" in query_lower
        or "calculate" in query_lower
    ):
        return (
            query
            + " Mode formula "
            + "discrete series continuous series "
            + "frequency modal class"
        )

    if "median" in query_lower and (
        "formula" in query_lower
        or "formulas" in query_lower
    ):
        return (
            query
            + " Median formula "
            + "discrete series continuous series "
            + "CF frequency class"
        )

    if "mean" in query_lower and (
        "formula" in query_lower
        or "formulas" in query_lower
    ):
        return (
            query
            + " Mean formula "
            + "discrete series continuous series "
            + "ΣFX ΣF"
        )

    return query


def search_documents(
    query: str,
    top_k: int = 3,
    filename: str | None = None,
    filenames: list[str] | None = None
):
    """
    Search relevant document chunks from ChromaDB.

    Supports:
    1. All documents
    2. One specific document
    3. Multiple specific documents

    Includes query expansion and retrieval debugging.
    """

    # =====================================================
    # VALIDATE QUERY
    # =====================================================

    if not query or not query.strip():
        return {
            "documents": [[]],
            "metadatas": [[]],
            "distances": [[]]
        }

    # =====================================================
    # BUILD BETTER SEARCH QUERY
    # =====================================================

    search_query = build_search_query(query)

    print("\n")
    print("==============================================")
    print("             SEARCH QUERY")
    print("==============================================")
    print("Original query:", query)
    print("Expanded query:", search_query)

    # =====================================================
    # CREATE QUERY EMBEDDING
    # =====================================================

    query_embedding = model.encode(
        [search_query],
        normalize_embeddings=True
    )

    # =====================================================
    # RETRIEVE MORE CANDIDATES
    # =====================================================

    candidate_k = max(top_k * 4, 12)

    # =====================================================
    # DOCUMENT FILTER
    # =====================================================

    where_filter = None

    # Multiple documents
    if filenames:

        where_filter = {
            "filename": {
                "$in": filenames
            }
        }

    # Single document
    elif filename:

        where_filter = {
            "filename": filename
        }

    # =====================================================
    # SEARCH CHROMADB
    # =====================================================

    if where_filter:

        results = collection.query(
            query_embeddings=query_embedding.tolist(),
            n_results=candidate_k,
            where=where_filter
        )

    else:

        results = collection.query(
            query_embeddings=query_embedding.tolist(),
            n_results=candidate_k
        )

    # =====================================================
    # EXTRACT RESULTS
    # =====================================================

    documents = results.get(
        "documents",
        [[]]
    )[0]

    metadatas = results.get(
        "metadatas",
        [[]]
    )[0]

    distances = results.get(
        "distances",
        [[]]
    )[0]

    # =====================================================
    # DEBUG - RAW RESULTS
    # =====================================================

    print("\n")
    print("==============================================")
    print("          CHROMADB RETRIEVAL DEBUG")
    print("==============================================")

    print("Query:", query)
    print("Search query:", search_query)
    print("Filename:", filename)
    print("Requested top_k:", top_k)
    print("Candidate results:", len(documents))

    # =====================================================
    # SHOW RAW RESULTS
    # =====================================================

    for i, (
        document,
        metadata,
        distance
    ) in enumerate(
        zip(
            documents,
            metadatas,
            distances
        )
    ):

        print("\n----------------------------------------------")
        print(f"RAW RESULT {i + 1}")

        print(
            "Filename:",
            metadata.get("filename")
        )

        print(
            "Page:",
            metadata.get("page")
        )

        print(
            "Distance:",
            distance
        )

        print(
            "Text:",
            document[:500]
        )

    print("\n==============================================")

    # =====================================================
    # CREATE RESULT OBJECTS
    # =====================================================

    retrieved = []

    for document, metadata, distance in zip(
        documents,
        metadatas,
        distances
    ):

        if not document:
            continue

        retrieved.append(
            {
                "document": document,
                "metadata": metadata,
                "distance": distance
            }
        )

    # =====================================================
    # SORT BY DISTANCE
    # =====================================================

    retrieved.sort(
        key=lambda item: item["distance"]
    )

    # =====================================================
    # SPECIAL BOOST FOR MODE
    # =====================================================

    query_lower = query.lower()

    if "mode" in query_lower:

        mode_results = []

        other_results = []

        for item in retrieved:

            text_lower = item["document"].lower()

            if "mode" in text_lower:

                mode_results.append(item)

            else:

                other_results.append(item)

        retrieved = mode_results + other_results

    # =====================================================
    # KEEP TOP_K
    # =====================================================

    filtered = retrieved[:top_k]

    # =====================================================
    # FINAL DEBUG
    # =====================================================

    print("\n")
    print("==============================================")
    print("             FINAL RETRIEVED CHUNKS")
    print("==============================================")

    print(
        "Final chunks:",
        len(filtered)
    )

    for i, item in enumerate(filtered):

        document = item["document"]
        metadata = item["metadata"]
        distance = item["distance"]

        print("\n----------------------------------------------")
        print(f"FINAL RESULT {i + 1}")

        print(
            "Filename:",
            metadata.get("filename")
        )

        print(
            "Page:",
            metadata.get("page")
        )

        print(
            "Distance:",
            distance
        )

        print(
            "Text:",
            document[:500]
        )

    print("\n==============================================")
    print("          END RETRIEVAL DEBUG")
    print("==============================================")
    print("\n")

    # =====================================================
    # RETURN RESULTS
    # =====================================================

    return {
        "documents": [
            [
                item["document"]
                for item in filtered
            ]
        ],

        "metadatas": [
            [
                item["metadata"]
                for item in filtered
            ]
        ],

        "distances": [
            [
                item["distance"]
                for item in filtered
            ]
        ]
    }