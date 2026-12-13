import { useEffect, useRef, useState } from "react";

import Icon from "./Icons";
import MarkdownMessage from "./MarkdownMessage";
import { languages } from "../lib/i18n";

function groupSourcesByDocument(sources = []) {
  const grouped = new Map();

  for (const source of sources) {
    if (!grouped.has(source.filename)) {
      grouped.set(source.filename, new Set());
    }

    if (source.page !== undefined && source.page !== null) {
      grouped.get(source.filename).add(source.page);
    }
  }

  return Array.from(grouped, ([filename, pages]) => ({
    filename,
    pages: Array.from(pages).sort((left, right) => left - right),
  }));
}

function MessageActions({ content, t }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard permission can be denied; ignore silently.
    }
  };

  return (
    <>
      <button
        type="button"
        className="message-action"
        onClick={copy}
        title={t.copyAnswer}
        aria-label={t.copyAnswer}
      >
        <Icon name={copied ? "check" : "copy"} size={13} />
        {copied ? t.copied : t.copyAnswer}
      </button>
    </>
  );
}

export default function ChatPanel({
  t,
  language,
  selectedDocuments,
  messages,
  isAsking,
  scopeLabel,
  onSend,
  onNewChat,
  disabled,
}) {
  const [draft, setDraft] = useState("");
  const endRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, isAsking]);

  useEffect(() => {
    const textarea = textareaRef.current;

    if (!textarea) {
      return;
    }

    textarea.style.height = "0px";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 180)}px`;
  }, [draft]);

  const submit = (value) => {
    const question = (value ?? draft).trim();

    if (!question || isAsking || disabled) {
      return;
    }

    onSend(question);
    setDraft("");
  };

  return (
    <section className="panel chat-panel">
      <header className="chat-header">
        <div className="chat-title">
          <span className="chat-avatar">
            <Icon name="spark" size={18} />
          </span>

          <div>
            <h2>{t.researchChat}</h2>
            <p>
              <span className="status-dot" />
              {scopeLabel}
            </p>
          </div>
        </div>

        <div className="chat-header-actions">
          <button type="button" className="ghost-btn" onClick={onNewChat}>
            <Icon name="plus" size={14} />
            {t.newChat}
          </button>
        </div>
      </header>

      {selectedDocuments.length > 0 && (
        <section className="selected-context" aria-label={t.selectedPdfs}>
          <div className="selected-context-heading">
            <Icon name="file" size={14} />
            <span>{t.selectedPdfs}</span>
            <span className="selected-context-count">
              {selectedDocuments.length}
            </span>
          </div>
          <div className="selected-context-list">
            {selectedDocuments.map((filename) => (
              <span className="selected-context-item" key={filename} title={filename}>
                <Icon name="file" size={13} />
                <span>{filename}</span>
              </span>
            ))}
          </div>
        </section>
      )}

      <div className="chat-scroll">
        {messages.length === 0 ? (
          <div className="welcome">
            <div className="welcome-badge">
              <Icon name="spark" size={26} />
            </div>

            <h3>{t.askAcrossPdfs}</h3>
            <p>{t.welcomeMessage}</p>

            <div className="suggestions">
              {t.suggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  className="suggestion"
                  disabled={disabled}
                  onClick={() => submit(suggestion)}
                >
                  <Icon name="chevron" size={13} />
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((message, index) => {
            const isUser = message.role === "user";
            const groupedSources = groupSourcesByDocument(message.sources);

            return (
              <div
                key={`${message.role}-${index}`}
                className={`message-row ${isUser ? "is-user" : "is-assistant"} ${
                  message.error ? "is-error" : ""
                }`}
              >
                {!isUser && (
                  <span className="assistant-avatar">
                    <Icon name="spark" size={15} />
                  </span>
                )}

                <div className="message-block">
                  <div className={`message-bubble ${isUser ? "user" : "assistant"}`}>
                    {isUser ? (
                      <p className="user-text">{message.content}</p>
                    ) : (
                      <MarkdownMessage content={message.content} />
                    )}
                  </div>

                  {!isUser && message.sources?.length > 0 && (
                    <div className="sources">
                      <span className="sources-label">{t.sources}</span>

                      <div className="source-documents">
                        {groupedSources.map(({ filename, pages }) => (
                          <div className="source-document" key={filename}>
                            <div className="source-document-name" title={filename}>
                              <Icon name="file" size={14} />
                              <span>{filename}</span>
                            </div>
                            <div className="source-pages">
                              {pages.map((page) => (
                                <span className="source-page" key={page}>
                                  {t.pageShort} {page}
                                </span>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {!isUser && message.content && (
                    <div className="message-footer">
                      {message.aiMode === "extractive" && (
                        <span className="mode-tag" title={t.providerUnavailable}>
                          {t.extractiveMode}
                        </span>
                      )}

                      <MessageActions
                        content={message.content}
                        t={t}
                      />
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}

        {isAsking && (
          <div className="message-row is-assistant">
            <span className="assistant-avatar">
              <Icon name="spark" size={15} />
            </span>

            <div className="message-bubble assistant thinking">
              <span />
              <span />
              <span />
              <em>{t.searchingDocuments}</em>
            </div>
          </div>
        )}

        <div ref={endRef} />
      </div>

      <form
        className={`composer ${disabled ? "is-disabled" : ""}`}
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <textarea
          ref={textareaRef}
          rows={1}
          value={draft}
          disabled={disabled || isAsking}
          lang={languages[language].speech}
          placeholder={
            disabled
              ? t.selectDocumentPlaceholder
              : t.askPlaceholder
          }
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              submit();
            }
          }}
        />

        <div className="composer-bottom">
          <span className="composer-hint" role="status" aria-live="polite">
            {t.composerHint}
          </span>

          <div className="composer-actions">
            <button
              type="submit"
              className="send-button"
              disabled={
                !draft.trim() ||
                disabled ||
                isAsking
              }
              aria-label={t.sendQuestion}
            >
              <Icon name="send" size={16} />
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
