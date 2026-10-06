def split_text_into_chunks(
    pages,
    chunk_size: int = 500,
    chunk_overlap: int = 100
):
    chunks = []

    for page in pages:
        text = page["text"]
        page_number = page["page"]

        start = 0

        while start < len(text):
            end = start + chunk_size

            chunk = text[start:end].strip()

            if chunk:
                chunks.append({
                    "text": chunk,
                    "page": page_number
                })

            start += chunk_size - chunk_overlap

    return chunks