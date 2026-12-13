import { useCallback, useEffect, useRef, useState } from "react";

import ChatPanel from "./components/ChatPanel";
import DocumentPanel from "./components/DocumentPanel";
import Icon from "./components/Icons";
import {
  askQuestion,
  clearHistory,
  deleteDocument,
  fetchDocuments,
  fetchHistory,
  reindexDocument,
  uploadDocuments,
} from "./lib/api";
import { languages, translations } from "./lib/i18n";
import "./App.css";

const SESSION_KEY = "documind.session-id";
const LANGUAGE_KEY = "documind.language";

function createSessionId() {
  return `session-${Date.now().toString(36)}-${Math.random()
    .toString(36)
    .slice(2, 8)}`;
}

function readSessionId() {
  try {
    const stored = window.localStorage.getItem(SESSION_KEY);

    if (stored) {
      return stored;
    }

    const created = createSessionId();
    window.localStorage.setItem(SESSION_KEY, created);
    return created;
  } catch {
    return createSessionId();
  }
}

function readLanguage() {
  try {
    const stored = window.localStorage.getItem(LANGUAGE_KEY);
    return stored && languages[stored] ? stored : "en";
  } catch {
    return "en";
  }
}

function summariseUpload(results = [], t) {
  const indexed = results.filter((item) => item.status === "indexed");
  const skipped = results.filter((item) => item.status === "skipped");
  const failed = results.filter((item) => item.status === "failed");

  const parts = [];

  if (indexed.length) {
    parts.push(t.indexedFiles(indexed.length));
  }

  if (skipped.length) {
    parts.push(t.alreadyUploaded(skipped.length));
  }

  if (failed.length) {
    parts.push(t.failedFiles(failed.length));
  }

  return {
    message: parts.join(" · ") || t.uploadFinished,
    tone: failed.length ? (indexed.length ? "info" : "error") : "success",
  };
}

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [selected, setSelected] = useState([]);
  const [messages, setMessages] = useState([]);
  const [isAsking, setIsAsking] = useState(false);
  const [sessionId, setSessionId] = useState(readSessionId);
  const [language, setLanguage] = useState(readLanguage);
  const [backendDown, setBackendDown] = useState(false);
  const [busyFilename, setBusyFilename] = useState("");
  const [upload, setUpload] = useState({
    busy: false,
    progress: 0,
    message: "",
    tone: "info",
  });

  const hasLoadedRef = useRef(false);
  const initialisedRef = useRef(false);
  const t = translations[language];

  /* =====================================================
     PERSIST SESSION
  ===================================================== */

  useEffect(() => {
    try {
      window.localStorage.setItem(SESSION_KEY, sessionId);
    } catch {
      // Private browsing: session simply will not persist.
    }
  }, [sessionId]);

  useEffect(() => {
    document.documentElement.lang = languages[language].speech;
    document.title = `DocuMind — ${t.subtitle}`;

    try {
      window.localStorage.setItem(LANGUAGE_KEY, language);
    } catch {
      // The selected language remains available until the page is closed.
    }
  }, [language, t.subtitle]);

  /* =====================================================
     LOAD DOCUMENTS + HISTORY
  ===================================================== */

  const loadDocuments = useCallback(async ({ selectNew = false } = {}) => {
    const data = await fetchDocuments();
    const list = data.documents || [];

    setDocuments(list);

    const indexed = list
      .filter((item) => item.indexed)
      .map((item) => item.filename);

    setSelected((previous) => {
      const stillThere = previous.filter((name) => indexed.includes(name));

      if (!hasLoadedRef.current) {
        return indexed;
      }

      if (selectNew) {
        return Array.from(new Set([...stillThere, ...indexed]));
      }

      return stillThere;
    });

    hasLoadedRef.current = true;
    setBackendDown(false);
  }, []);

  const loadHistory = useCallback(async () => {
    try {
      const data = await fetchHistory(sessionId);

      const restored = (data.messages || [])
        .filter((message) => message.content?.trim())
        .slice(-40)
        .map((message) => ({
          role: message.role,
          content: message.content,
          sources: [],
        }));

      setMessages(restored);
    } catch {
      // A missing history endpoint should not stop the app from working.
    }
  }, [sessionId]);

  useEffect(() => {
    if (initialisedRef.current) {
      return;
    }

    initialisedRef.current = true;

    (async () => {
      try {
        await Promise.all([loadDocuments(), loadHistory()]);
      } catch (error) {
        setBackendDown(true);
        setUpload({
          busy: false,
          progress: 0,
          message: error.message,
          tone: "error",
        });
      }
    })();
  }, [loadDocuments, loadHistory]);

  /* =====================================================
     SELECTION
  ===================================================== */

  const toggleDocument = (filename) => {
    const target = documents.find(
      (document) => document.filename === filename,
    );

    if (target && !target.indexed) {
      setUpload({
        busy: false,
        progress: 0,
        message: t.reindexBeforeChat,
        tone: "info",
      });
      return;
    }

    setSelected((previous) =>
      previous.includes(filename)
        ? previous.filter((name) => name !== filename)
        : [...previous, filename],
    );
  };

  const selectAll = () => {
    setSelected(
      documents
        .filter((document) => document.indexed)
        .map((document) => document.filename),
    );
  };

  const clearSelection = () => setSelected([]);

  /* =====================================================
     UPLOAD
  ===================================================== */

  const handleUpload = async (files) => {
    setUpload({
      busy: true,
      progress: 0,
      message: t.uploadingFiles(files.length),
      tone: "info",
    });

    try {
      const data = await uploadDocuments(files, (progress) => {
        setUpload((previous) => ({ ...previous, progress }));
      });

      const summary = summariseUpload(data?.results, t);
      const failures = (data?.results || [])
        .filter((item) => item.status === "failed")
        .map((item) => `${item.filename}: ${item.message}`);

      setUpload({
        busy: false,
        progress: 100,
        message: failures.length
          ? `${summary.message}. ${failures.join(" ")}`
          : summary.message,
        tone: summary.tone,
      });

      await loadDocuments({ selectNew: true });
    } catch (error) {
      setUpload({
        busy: false,
        progress: 0,
        message: error.message,
        tone: "error",
      });

      if (error.message.includes("Cannot reach")) {
        setBackendDown(true);
      }
    }
  };

  /* =====================================================
     DELETE / RE-INDEX
  ===================================================== */

  const handleDelete = async (filename) => {
    const confirmed = window.confirm(
      t.confirmDelete(filename),
    );

    if (!confirmed) {
      return;
    }

    try {
      await deleteDocument(filename);

      setSelected((previous) =>
        previous.filter((name) => name !== filename),
      );
      setUpload({
        busy: false,
        progress: 0,
        message: t.deletedFile(filename),
        tone: "success",
      });

      await loadDocuments();
    } catch (error) {
      setUpload({
        busy: false,
        progress: 0,
        message: error.message,
        tone: "error",
      });
    }
  };

  const handleReindex = async (filename) => {
    setBusyFilename(filename);

    try {
      const data = await reindexDocument(filename);

      setUpload({
        busy: false,
        progress: 0,
        message: t.reindexedFile(filename, data.chunks),
        tone: "success",
      });

      await loadDocuments({ selectNew: data.chunks > 0 });
    } catch (error) {
      setUpload({
        busy: false,
        progress: 0,
        message: error.message,
        tone: "error",
      });
    } finally {
      setBusyFilename("");
    }
  };

  /* =====================================================
     ASK
  ===================================================== */

  const handleSend = async (question) => {
    const indexedSelection = selected.filter((name) =>
      documents.some((document) => document.filename === name && document.indexed),
    );

    if (!indexedSelection.length || isAsking) {
      return;
    }

    const indexedDocuments = documents.filter((document) => document.indexed);
    const allSelected = indexedSelection.length === indexedDocuments.length;

    setMessages((previous) => [
      ...previous,
      { role: "user", content: question },
    ]);
    setIsAsking(true);

    try {
      const data = await askQuestion({
        question,
        filenames: allSelected ? null : indexedSelection,
        sessionId,
        topK: allSelected && indexedDocuments.length > 1 ? 8 : 6,
        responseLanguage: language,
      });

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: data.answer,
          sources: data.sources || [],
          aiMode: data.ai_mode,
        },
      ]);
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: `**${t.couldNotAnswer}**\n\n${error.message}`,
          sources: [],
          error: true,
        },
      ]);
    } finally {
      setIsAsking(false);
    }
  };

  /* =====================================================
     NEW CHAT
  ===================================================== */

  const handleNewChat = () => {
    const previousSession = sessionId;

    setMessages([]);
    setIsAsking(false);

    const nextSession = createSessionId();
    setSessionId(nextSession);

    // Best-effort cleanup; the new session is already isolated either way.
    clearHistory(previousSession).catch(() => {});
  };

  /* =====================================================
     DERIVED
  ===================================================== */

  const indexedCount = documents.filter((document) => document.indexed).length;

  const scopeLabel = (() => {
    if (!documents.length) {
      return t.uploadToStart;
    }

    if (!selected.length) {
      return t.noDocumentSelected;
    }

    if (selected.length === indexedCount) {
      return t.allDocumentsInContext(indexedCount);
    }

    return t.selectedDocumentsInContext(selected.length, indexedCount);
  })();

  /* =====================================================
     UI
  ===================================================== */

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand">
          <span className="brand-mark">
            <Icon name="spark" size={22} />
          </span>

          <div className="brand-text">
            <h1>DocuMind</h1>
            <p>{t.subtitle}</p>
          </div>
        </div>

        <div className="header-controls">
          <div className="header-tags">
            <span className="header-tag">
              <Icon name="layers" size={13} />
              {t.multiPdf}
            </span>
            <span className="header-tag">
              <Icon name="book" size={13} />
              {t.pageCitations}
            </span>
          </div>

          <label className="language-control">
            <span className="sr-only">{t.language}</span>
            <select
              className="language-select"
              aria-label={t.language}
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
            >
              {Object.entries(languages).map(([code, option]) => (
                <option key={code} value={code}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
        </div>
      </header>

      <main className="app-main">
        <DocumentPanel
          t={t}
          documents={documents}
          selected={selected}
          onToggle={toggleDocument}
          onSelectAll={selectAll}
          onClearSelection={clearSelection}
          onUpload={handleUpload}
          onDelete={handleDelete}
          onReindex={handleReindex}
          upload={upload}
          busyFilename={busyFilename}
        />

        <div className="chat-column">
          {backendDown && (
            <div className="backend-banner">
              <Icon name="alert" size={16} />
              <span>
                {t.backendOffline} <code>uvicorn app.main:app --reload</code>,{" "}
                {t.thenReload}
              </span>
              <button
                type="button"
                onClick={async () => {
                  try {
                    await loadDocuments();
                    setUpload((previous) => ({ ...previous, message: "" }));
                  } catch {
                    setBackendDown(true);
                  }
                }}
              >
                {t.retry}
              </button>
            </div>
          )}

          <ChatPanel
            messages={messages}
            t={t}
            language={language}
            selectedDocuments={selected}
            isAsking={isAsking}
            scopeLabel={scopeLabel}
            onSend={handleSend}
            onNewChat={handleNewChat}
            disabled={!selected.length}
          />
        </div>
      </main>

      <footer className="app-footer">
        FastAPI · ChromaDB · sentence embeddings
      </footer>
    </div>
  );
}
