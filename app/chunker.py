import re

from app.text_utils import clean_extracted_text


_WHITESPACE = re.compile(r"[ \t]+")
_SENTENCE_BREAK = re.compile(r"[.!?।]\s|\n\n")


def _collapse_whitespace(text: str) -> str:
    text = clean_extracted_text(text)
    text = _WHITESPACE.sub(" ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_page_text(text: str, chunk_size: int, chunk_overlap: int):
    """Split one page on sentence/word boundaries instead of raw characters."""

    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    text_length = len(text)

    while start < text_length:
        hard_end = min(start + chunk_size, text_length)
        end = hard_end

        if hard_end < text_length:
            window = text[start:hard_end]

            # Prefer the last sentence boundary in the second half of the
            # window so chunks stay readable.
            best_break = -1

            for match in _SENTENCE_BREAK.finditer(window):
                if match.end() > len(window) * 0.55:
                    best_break = start + match.end()

            if best_break > start:
                end = best_break
            else:
                space = text.rfind(
                    " ",
                    start + int(chunk_size * 0.6),
                    hard_end,
                )

                if space > start:
                    end = space

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= text_length:
            break

        next_start = max(0, end - chunk_overlap)

        # Never start in the middle of a word.
        if next_start > 0:
            space = text.rfind(" ", max(0, next_start - 40), next_start + 40)

            if space != -1:
                next_start = space + 1

        if next_start <= start:
            next_start = end

        start = next_start

    return chunks


def split_text_into_chunks(
    pages,
    chunk_size: int = 900,
    chunk_overlap: int = 150,
):
    """Split extracted pages into overlapping, readable chunks.

    ``pages`` is the output of :func:`app.pdf_processor.extract_text_from_pdf`.
    Every chunk keeps its page number and an index so citations stay accurate.
    """

    if chunk_overlap >= chunk_size:
        chunk_overlap = max(0, chunk_size // 5)

    chunks = []

    for page in pages:
        text = _collapse_whitespace(page.get("text", ""))
        page_number = page.get("page", 0)

        if not text:
            continue

        for index, chunk_text in enumerate(
            _split_page_text(text, chunk_size, chunk_overlap)
        ):
            chunks.append({
                "text": chunk_text,
                "page": page_number,
                "chunk_index": index,
            })

    return chunks
