from pypdf import PdfReader


def extract_text_from_pdf(file_path: str):
    """Extract text page by page.

    Returns a list of ``{"text": str, "page": int}`` for every page that
    contains readable text. Password-protected and corrupt PDFs raise a
    ValueError with a message that can be shown to the user.
    """

    try:
        reader = PdfReader(file_path)
    except Exception as exc:  # pypdf raises several different types
        raise ValueError(f"Could not open PDF: {exc}") from exc

    if reader.is_encrypted:
        try:
            # Many "protected" PDFs use an empty password.
            reader.decrypt("")
        except Exception as exc:
            raise ValueError(
                "PDF is password protected. Please upload an unlocked copy."
            ) from exc

    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception:
            # A single broken page should not fail the whole document.
            page_text = ""

        page_text = page_text.strip()

        if page_text:
            pages.append({
                "text": page_text,
                "page": page_number,
            })

    return pages


def get_pdf_page_count(file_path: str) -> int:
    try:
        reader = PdfReader(file_path)
        return len(reader.pages)
    except Exception:
        return 0
