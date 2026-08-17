import chromadb

client = chromadb.PersistentClient(path="app/chroma_db")

collection = client.get_or_create_collection(
    name="documents"
)


def store_embeddings(chunks, embeddings, filename):
    ids = [
        f"{filename}_{i}"
        for i in range(len(chunks))
    ]

    collection.add(
        ids=ids,
        documents=chunks,
        embeddings=embeddings.tolist(),
        metadatas=[
            {"filename": filename}
            for _ in chunks
        ]
    )

    return len(chunks)