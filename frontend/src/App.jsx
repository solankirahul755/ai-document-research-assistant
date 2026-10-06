import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import "./App.css";

const API_URL = "http://127.0.0.1:8000";

/* =====================================================
   MARKDOWN TABLE NORMALIZER
===================================================== */

const normalizeMarkdownTables = (text) => {
  if (!text || !text.includes("|")) {
    return text;
  }

  let cleaned = text;

  // Remove escaped pipes
  cleaned = cleaned.replace(/\\\|/g, "|");

  // Detect markdown table
  const tableStart = cleaned.search(
    /\|\s*[^|\n]+\s*\|\s*[^|\n]+\s*\|\s*[^|\n]+\s*\|/
  );

  if (tableStart === -1) {
    return cleaned;
  }

  const beforeTable = cleaned.substring(0, tableStart).trim();

  const tableText = cleaned.substring(tableStart);

  // Find separator row
  const separatorMatch = tableText.match(
    /\|\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|/
  );

  if (!separatorMatch) {
    return cleaned;
  }

  const separatorStart = separatorMatch.index;

  // Header
  const headerText = tableText.substring(
    0,
    separatorStart
  );

  const headerCells = headerText
    .split("|")
    .map((cell) => cell.trim())
    .filter(Boolean);

  if (headerCells.length < 2) {
    return cleaned;
  }

  const columnCount = headerCells.length;

  // Data after separator
  const afterSeparator = tableText.substring(
    separatorStart + separatorMatch[0].length
  );

  const cells = afterSeparator
    .split("|")
    .map((cell) => cell.trim())
    .filter(Boolean);

  const rows = [];

  for (let i = 0; i < cells.length; i += columnCount) {
    const row = cells.slice(
      i,
      i + columnCount
    );

    if (row.length === columnCount) {
      rows.push(row);
    }
  }

  // Header
  const header =
    `| ${headerCells.join(" | ")} |`;

  // Separator
  const separator =
    `| ${headerCells.map(() => "---").join(" | ")} |`;

  // Rows
  const formattedRows = rows.map(
    (row) =>
      `| ${row.join(" | ")} |`
  );

  const formattedTable = [
    header,
    separator,
    ...formattedRows,
  ].join("\n");

  if (beforeTable) {
    return `${beforeTable}\n\n${formattedTable}`;
  }

  return formattedTable;
};


/* =====================================================
   LATEX NORMALIZER
===================================================== */

const normalizeLatex = (text) => {
  if (!text) return text;

  let cleaned = text;

  // =========================================
  // BASIC CLEANUP
  // =========================================

  // Remove strange escaped pipes
  cleaned = cleaned.replace(/\\\|/g, "|");

  // Remove $$ followed by pipe
  cleaned = cleaned.replace(/\$\$\s*\|/g, "$$");

  // Remove pipe-only lines
  cleaned = cleaned.replace(/^\s*\|\s*$/gm, "");

  // Remove unnecessary escaped markdown stars
  cleaned = cleaned.replace(/\\\*/g, "*");


  // =========================================
  // FIX MALFORMED LATEX
  // =========================================

  // 	ext {Mode } -> \text{Mode }
  cleaned = cleaned.replace(
    /\\text\s*\{/g,
    "\\text{"
  );

  // Fix Mode formula
  cleaned = cleaned.replace(
    /\\text\{Mode\s*\}\s*\(Z\)\s*=\s*([^\n$]+)/g,
    "$$\\text{Mode }(Z) = $1$$"
  );

  // Fix Median formula
  cleaned = cleaned.replace(
    /\\text\{Median\s*\}\s*\(M\)\s*=\s*([^\n$]+)/g,
    "$$\\text{Median }(M) = $1$$"
  );


  // =========================================
  // REMOVE BAD LATEX LEFTOVERS
  // =========================================

  // Example:
  // \* $n = ...
  // becomes:
  // - $n = ...
  cleaned = cleaned.replace(
    /^\s*\\?\*\s+(?=\$)/gm,
    "- "
  );

  // Remove duplicated markdown stars around formulas
  cleaned = cleaned.replace(
    /\*\*\s*\$([^$]+)\$\s*\*\*/g,
    "$$$1$$"
  );


  // =========================================
  // CLEAN HORIZONTAL RULES
  // =========================================

  cleaned = cleaned.replace(
    /^\s*---\s*$/gm,
    ""
  );


  // =========================================
  // CLEAN EXCESSIVE NEWLINES
  // =========================================

  cleaned = cleaned.replace(
    /\n{3,}/g,
    "\n\n"
  );

  return cleaned.trim();
};


/* =====================================================
   APP
===================================================== */

function App() {

  const [selectedFile, setSelectedFile] =
    useState(null);

  const [uploadMessage, setUploadMessage] =
    useState("");

  const [documents, setDocuments] =
    useState([]);

  const [selectedDocument, setSelectedDocument] =
    useState("");

  const [question, setQuestion] =
    useState("");

  const [messages, setMessages] =
    useState([]);

  const [isAsking, setIsAsking] =
    useState(false);

  const [sessionId] =
    useState("student-001");


  /* =====================================================
     AUTO SCROLL
  ===================================================== */

  const chatEndRef = useRef(null);

  useEffect(() => {

    chatEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });

  }, [messages, isAsking]);


  /* =====================================================
     LOAD DOCUMENTS
  ===================================================== */

  const loadDocuments = async () => {

    try {

      const response = await fetch(
        `${API_URL}/api/documents`
      );

      if (!response.ok) {

        throw new Error(
          "Could not load documents"
        );

      }

      const data =
        await response.json();

      setDocuments(
        data.documents || []
      );

    } catch (error) {

      console.error(
        "Error loading documents:",
        error
      );

    }

  };


  useEffect(() => {

    loadDocuments();

  }, []);


  /* =====================================================
     FILE SELECT
  ===================================================== */

  const handleFileChange = (event) => {

    const file =
      event.target.files[0];

    if (!file) {
      return;
    }

    if (
      !file.name
        .toLowerCase()
        .endsWith(".pdf")
    ) {

      setUploadMessage(
        "Only PDF files are allowed."
      );

      setSelectedFile(null);

      return;
    }

    setSelectedFile(file);

    setUploadMessage("");

  };


  /* =====================================================
     UPLOAD PDF
  ===================================================== */

  const handleUpload = async () => {

    if (!selectedFile) {

      setUploadMessage(
        "Please select a PDF first."
      );

      return;
    }

    const formData =
      new FormData();

    formData.append(
      "file",
      selectedFile
    );

    try {

      setUploadMessage(
        "Uploading and processing..."
      );

      const response =
        await fetch(
          `${API_URL}/api/upload`,
          {
            method: "POST",
            body: formData,
          }
        );

      const data =
        await response.json();

      if (!response.ok) {

        throw new Error(
          data.detail ||
          "Upload failed"
        );

      }

      setUploadMessage(
        `Uploaded successfully: ${data.filename}`
      );

      setSelectedFile(null);

      await loadDocuments();

    } catch (error) {

      setUploadMessage(
        `Error: ${error.message}`
      );

    }

  };


  /* =====================================================
     DELETE DOCUMENT
  ===================================================== */

  const handleDelete = async (
    filename
  ) => {

    try {

      const response =
        await fetch(
          `${API_URL}/api/documents/${encodeURIComponent(
            filename
          )}`,
          {
            method: "DELETE",
          }
        );

      const data =
        await response.json();

      if (!response.ok) {

        throw new Error(
          data.detail ||
          "Delete failed"
        );

      }

      setUploadMessage(
        data.message
      );

      if (
        selectedDocument === filename
      ) {

        setSelectedDocument("");

        setMessages([]);

      }

      await loadDocuments();

    } catch (error) {

      setUploadMessage(
        `Error: ${error.message}`
      );

    }

  };


  /* =====================================================
     SELECT DOCUMENT
  ===================================================== */

  const handleSelectDocument = (
    filename
  ) => {

    setSelectedDocument(
      filename
    );

    setMessages([]);

  };


  /* =====================================================
     NEW CHAT
  ===================================================== */

  const handleNewChat = () => {

    setMessages([]);

    setQuestion("");

  };


  /* =====================================================
     ASK QUESTION
  ===================================================== */

  const handleAsk = async () => {

    if (
      !question.trim() ||
      isAsking
    ) {
      return;
    }

    if (!selectedDocument) {

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content:
            "Please select a document first.",
        },
      ]);

      return;
    }

    const userQuestion =
      question.trim();

    setMessages((prev) => [
      ...prev,
      {
        role: "user",
        content: userQuestion,
      },
    ]);

    setQuestion("");

    setIsAsking(true);

    try {

      const response =
        await fetch(
          `${API_URL}/api/ask`,
          {
            method: "POST",

            headers: {
              "Content-Type":
                "application/json",
            },

            body: JSON.stringify({
              question:
                userQuestion,

              top_k: 6,

              filename:
                selectedDocument,

              session_id:
                sessionId,
            }),
          }
        );

      const data =
        await response.json();

      if (!response.ok) {

        throw new Error(
          data.detail ||
          "Failed to get answer"
        );

      }

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",

          content:
            data.answer,

          sources:
            data.sources || [],
        },
      ]);

    } catch (error) {

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",

          content:
            `Error: ${error.message}`,
        },
      ]);

    } finally {

      setIsAsking(false);

    }

  };


  /* =====================================================
     UI
  ===================================================== */

  return (

    <div className="app">

      {/* HEADER */}

      <header className="header">

        <div className="header-content">

          <div>

            <h1>
              AI Document Research Assistant
            </h1>

            <p>
              Ask questions from your
              uploaded documents
            </p>

          </div>

          <button
            className="new-chat-btn"
            onClick={handleNewChat}
          >
            + New Chat
          </button>

        </div>

      </header>


      <main className="main">


        {/* DOCUMENT SECTION */}

        <section className="document-section">

          <h2>
            Documents
          </h2>


          <div className="document-box">

            <input
              type="file"
              accept=".pdf"
              onChange={
                handleFileChange
              }
            />


            {selectedFile && (

              <p>

                Selected:{" "}

                <strong>
                  {selectedFile.name}
                </strong>

              </p>

            )}


            <button
              className="upload-btn"
              onClick={handleUpload}
            >
              Upload PDF
            </button>


            {uploadMessage && (

              <p className="upload-message">

                {uploadMessage}

              </p>

            )}

          </div>


          <div className="document-list">

            <h3>
              Uploaded Documents
            </h3>


            {documents.length === 0 ? (

              <p>
                No documents uploaded.
              </p>

            ) : (

              documents.map(
                (document) => (

                  <div
                    className={
                      selectedDocument ===
                      document.filename
                        ? "document-item selected-document"
                        : "document-item"
                    }

                    key={
                      document.filename
                    }
                  >

                    <button
                      className="document-name"

                      onClick={() =>
                        handleSelectDocument(
                          document.filename
                        )
                      }
                    >
                      📄{" "}
                      {document.filename}
                    </button>


                    <button
                      className="delete-btn"

                      onClick={() =>
                        handleDelete(
                          document.filename
                        )
                      }
                    >
                      Delete
                    </button>

                  </div>

                )
              )

            )}

          </div>

        </section>


        {/* CHAT SECTION */}

        <section className="chat-section">


          <div className="chat-header">

            <div>

              <h2>
                Chat
              </h2>


              {selectedDocument && (

                <div className="selected-file">

                  📄{" "}
                  {selectedDocument}

                </div>

              )}

            </div>


            <button
              className="clear-chat-btn"
              onClick={
                handleNewChat
              }
            >
              Clear
            </button>

          </div>


          {/* CHAT */}

          <div className="chat-box">

            {messages.length === 0 ? (

              <div className="welcome-message">

                <div className="welcome-icon">
                  ✨
                </div>

                <h3>
                  Welcome
                </h3>

                <p>
                  Select a document and ask
                  a question to get started.
                </p>

              </div>

            ) : (

              messages.map(
                (message, index) => (

                  <div
                    key={index}

                    className={
                      message.role === "user"
                        ? "message-row user-row"
                        : "message-row assistant-row"
                    }
                  >

                    <div
                      className={
                        message.role === "user"
                          ? "message user-message"
                          : "message assistant-message"
                      }
                    >

                      <div className="message-content">

                        <ReactMarkdown
                          remarkPlugins={[
                            remarkMath,
                          ]}
                          rehypePlugins={[
                            rehypeKatex,
                          ]}
                        >

                          {
                            normalizeLatex(
                              normalizeMarkdownTables(
                                message.content
                              )
                            )
                          }

                        </ReactMarkdown>

                      </div>


                      {/* SOURCES */}

                      {message.sources &&
                        message.sources.length >
                          0 && (

                          <div className="sources">

                            <div className="sources-title">
                              Sources
                            </div>


                            {message.sources.map(
                              (
                                source,
                                sourceIndex
                              ) => (

                                <div
                                  className="source-item"
                                  key={
                                    sourceIndex
                                  }
                                >

                                  📄{" "}
                                  {
                                    source.filename
                                  }

                                  {" — Page "}

                                  {
                                    source.page
                                  }

                                </div>

                              )
                            )}

                          </div>

                        )}

                    </div>

                  </div>

                )

              )

            )}


            {/* THINKING */}

            {isAsking && (

              <div className="message-row assistant-row">

                <div className="message assistant-message thinking-message">

                  <div className="thinking-indicator">

                    <span></span>
                    <span></span>
                    <span></span>

                  </div>

                </div>

              </div>

            )}


            <div
              ref={chatEndRef}
            />

          </div>


          {/* QUESTION INPUT */}

          <div className="question-box">

            <input
              type="text"

              placeholder={
                selectedDocument
                  ? "Ask a question..."
                  : "Select a document first..."
              }

              value={question}

              disabled={
                !selectedDocument ||
                isAsking
              }

              onChange={(e) =>
                setQuestion(
                  e.target.value
                )
              }

              onKeyDown={(e) => {

                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !isAsking
                ) {

                  e.preventDefault();

                  handleAsk();

                }

              }}

            />


            <button
              className="send-btn"

              onClick={handleAsk}

              disabled={
                !question.trim() ||
                !selectedDocument ||
                isAsking
              }
            >

              {isAsking
                ? "..."
                : "Send"}

            </button>

          </div>

        </section>

      </main>

    </div>

  );

}

export default App;