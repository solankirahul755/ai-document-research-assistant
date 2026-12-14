# DocuMind — AI Document Research Assistant

A multi-PDF research assistant. Upload several PDFs, pick which ones matter,
and ask questions in a chat. Answers are grounded **only** in the selected
documents and come with page citations.

Built with FastAPI, ChromaDB, sentence embeddings and Google Gemini, with a
React + Vite frontend.

![stack](https://img.shields.io/badge/FastAPI-0.141-009688)
![stack](https://img.shields.io/badge/React-19-61dafb)
![stack](https://img.shields.io/badge/ChromaDB-1.5-ff6b6b)
![stack](https://img.shields.io/badge/Gemini-3.6-4285f4)

---

## Features

- **Multi-PDF upload** — drag and drop several PDFs at once, or add more later.
- **Multi-PDF selection** — tick the documents to search. Select all, or scope
  the chat to one or two PDFs.
- **Balanced retrieval** — every selected PDF contributes context instead of
  one big document dominating the results.
- **Cross-document answers** — when a question spans multiple PDFs, the answer
  is structured into a direct answer, per-document findings, common points and
  differences.
- **Page citations** — every answer shows the source file and page.
- **Follow-up aware** — “explain it with an example” keeps the previous topic.
- **Multilingual interface and answers** — choose English, Gujarati or Hindi.
- **Clean chat UI** — Markdown, tables, LaTeX/KaTeX formulas, copy answer,
  typing indicator, suggested prompts, responsive layout.
- **Per-session history** — stored in SQLite, cleared by “New chat”.
- **Resilient pipeline** — duplicate detection, file-size limits, safe file
  names, re-index button, and an extractive fallback if Gemini is unavailable.

---

## Quick start

### 1. Backend

```powershell
# from the project root
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

copy .env.example .env
# open .env and put your real GEMINI_API_KEY in it

uvicorn app.main:app --reload
```

API docs: <http://127.0.0.1:8000/docs>

### 2. Frontend (development)

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to the backend, so no extra
configuration is needed.

### 3. Single-server build (optional)

```powershell
cd frontend
npm run build
cd ..
uvicorn app.main:app
```

FastAPI serves the built React app at <http://127.0.0.1:8000/>.

### 4. Free demo deployment

The React frontend can be deployed to Vercel and the FastAPI backend to Render.
Set `VITE_API_URL` in the Vercel project to the Render service URL, and set
`GEMINI_API_KEY` and `CORS_ORIGINS` in Render to the Gemini key and Vercel
frontend URL. Keep these values in the hosting providers' environment settings,
not in source control.

Free Render services may sleep when idle and use an ephemeral filesystem.
Uploaded PDFs, the vector index, and chat history may be lost when the service
restarts or redeploys.

---

## How it works

```
PDF upload
   │
   ├─ pypdf extraction (page by page)
   ├─ clean PDF glyphs / ligatures
   ├─ sentence-aware chunking (~900 chars, 150 overlap)
   ├─ embeddings: Chroma ONNX all-MiniLM-L6-v2 (384-d, normalized)
   └─ ChromaDB (persistent, one collection)

Question
   │
   ├─ resolve selected PDFs
   ├─ history-aware query rewrite for follow-ups
   ├─ per-document vector search + balanced merge
   ├─ build context with Document + Page headers
   ├─ Gemini (structured prompt, document-only grounding)
   └─ answer + unique (file, page) sources
```

### Why ONNX instead of PyTorch?

The original project used `sentence-transformers`, which loads PyTorch at
import time. On machines where Application Control blocks
`torch_python.dll`, the whole app fails to start. The default backend is now
ChromaDB's bundled **ONNX** build of the same `all-MiniLM-L6-v2` model, which
is smaller, faster, and avoids PyTorch entirely. `sentence-transformers` is
still used automatically if ONNX cannot load.

An existing Chroma collection is re-embedded once on startup when the
embedding version changes.

---

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/upload` | Upload one or many PDFs (`files` field, or legacy `file`) |
| `GET` | `/api/documents` | List PDFs with page/chunk/index status |
| `DELETE` | `/api/documents/{filename}` | Delete the PDF and its vectors |
| `POST` | `/api/documents/{filename}/reindex` | Rebuild the index for one PDF |
| `POST` | `/api/ask` | Ask a question across `filenames` (or all) |
| `POST` | `/api/search` | Inspect raw retrieval results |
| `GET` | `/api/history/{session_id}` | Load a chat session |
| `DELETE` | `/api/history/{session_id}` | Clear a chat session |
| `GET` | `/api/sessions` | List recent sessions |
| `GET` | `/api/health` | Vector store + LLM status |

### Ask example

```json
{
  "question": "Compare the topics covered in these PDFs.",
  "filenames": ["dbms-unit-3.pdf", "maths-unit-3.pdf"],
  "session_id": "session-abc",
  "response_language": "en",
  "top_k": 8
}
```

Response:

```json
{
  "answer": "...",
  "sources": [
    { "filename": "dbms-unit-3.pdf", "page": 4 },
    { "filename": "maths-unit-3.pdf", "page": 8 }
  ],
  "documents_used": ["dbms-unit-3.pdf", "maths-unit-3.pdf"],
  "chunks_used": 8,
  "ai_mode": "gemini",
  "model": "gemini-3.6-flash"
}
```

`ai_mode` is `gemini` for a model answer, `extractive` when the model is
unavailable, and `none` when there is nothing to answer from.
Set the optional `response_language` field to `en`, `gu` or `hi` to choose the
answer language; it defaults to `en`.

---

## Project layout

```
app/
  api/
    documents.py      list / delete / re-index
    search.py         search, ask, history
    upload.py         multi-file upload
  config.py           paths, limits, model settings
  database.py         SQLAlchemy engine + tiny migration
  models.py           ChatMessage, Document
  chat_memory.py      history helpers
  pdf_processor.py    pypdf extraction
  text_utils.py       PDF glyph clean-up
  chunker.py          sentence-aware chunking
  embeddings.py       ONNX / sentence-transformers embeddings
  vector_store.py     ChromaDB read/write + version migration
  retriever.py        balanced multi-document retrieval
  document_service.py shared upload/re-index pipeline
  llm_service.py      Gemini prompt + extractive fallback
  main.py             FastAPI app

frontend/
  src/
    components/       DocumentPanel, ChatPanel, MarkdownMessage, Icons
    lib/              api client, markdown/LaTeX normalisers, formatters
    App.jsx           state + layout
    App.css           design system
```

---

## Notes for a public demo

- **Never commit `.env`.** It is git-ignored now; use `.env.example` as the
  template and rotate any key that was exposed.
- The upload limit defaults to **25 MB per PDF** and **10 files per request**;
  change `MAX_UPLOAD_MB` and `MAX_FILES_PER_UPLOAD` in `.env`.
- Scanned/image-only PDFs have no text layer. The app reports a clear error;
  OCR is not included.
- For a fully offline answer mode, leave `GEMINI_API_KEY` empty. The app will
  return the most relevant document passages instead of a generated answer.
