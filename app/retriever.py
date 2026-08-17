from app.embeddings import model
from app.vector_store import collection


def search_documents(query: str, top_k: int = 3):
    query_embedding = model.encode([query])

    results = collection.query(
        query_embeddings=query_embedding.tolist(),
        n_results=top_k
    )

    return results