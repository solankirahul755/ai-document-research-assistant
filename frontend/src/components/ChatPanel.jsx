import { useEffect, useRef, useState } from "react";

import Icon from "./Icons";
import MarkdownMessage from "./MarkdownMessage";
import { languages } from "../lib/i18n";

function MessageActions({
  content,
  t,
  onSpeak,
  isSpeaking,
  speechOutputSupported,
}) {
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
      <button
        type="button"
        className="message-action"
        onClick={onSpeak}
        disabled={!speechOutputSupported}
        title={
          speechOutputSupported
            ? isSpeaking
              ? t.stopSpeaking
              : t.listen
            : t.speechOutputUnavailable
        }
        aria-label={isSpeaking ? t.stopSpeaking : t.listen}
      >
        <Icon name={isSpeaking ? "stop" : "volume"} size={13} />
        {isSpeaking ? t.stopSpeaking : t.listen}
      </button>
    </>
  );
}

export default function ChatPanel({
  t,
  language,
  messages,
  isAsking,
  scopeLabel,
  onSend,
  onNewChat,
  disabled,
}) {
  const [draft, setDraft] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState("");
  const [voiceStatusLanguage, setVoiceStatusLanguage] = useState(language);
  const [speakingIndex, setSpeakingIndex] = useState(null);
  const endRef = useRef(null);
  const textareaRef = useRef(null);
  const recognitionRef = useRef(null);
  const speechRecognitionSupported =
    typeof window !== "undefined" &&
    Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
  const speechOutputSupported =
    typeof window !== "undefined" &&
    Boolean(window.speechSynthesis && window.SpeechSynthesisUtterance);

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

  useEffect(() => {
    recognitionRef.current?.abort();
    window.speechSynthesis?.cancel();
  }, [language]);

  useEffect(
    () => () => {
      recognitionRef.current?.abort();
      window.speechSynthesis?.cancel();
    },
    [],
  );

  const toggleVoiceInput = () => {
    if (!speechRecognitionSupported) {
      setVoiceStatus(t.voiceInputUnsupported);
      setVoiceStatusLanguage(language);
      return;
    }

    if (recognitionRef.current) {
      recognitionRef.current.stop();
      return;
    }

    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRecognition();
    recognition.lang = languages[language].speech;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.onstart = () => {
      setIsListening(true);
      setVoiceStatus("");
    };
    recognition.onresult = (event) => {
      const transcript = event.results[event.resultIndex][0].transcript.trim();
      if (transcript) {
        setDraft((previous) => `${previous.trim()} ${transcript}`.trim());
        setVoiceStatus(t.voiceCaptured);
      }
    };
    recognition.onerror = (event) => {
      const permissionDenied =
        event.error === "not-allowed" || event.error === "service-not-allowed";
      setVoiceStatus(
        permissionDenied ? t.voicePermissionError : t.voiceInputError,
      );
      setVoiceStatusLanguage(language);
      setIsListening(false);
      recognitionRef.current = null;
    };
    recognition.onend = () => {
      setIsListening(false);
      recognitionRef.current = null;
    };

    recognitionRef.current = recognition;

    try {
      recognition.start();
    } catch {
      recognitionRef.current = null;
      setIsListening(false);
      setVoiceStatus(t.voiceInputError);
      setVoiceStatusLanguage(language);
    }
  };

  const toggleSpeechOutput = (content, index) => {
    if (!speechOutputSupported) {
      setVoiceStatus(t.speechOutputUnavailable);
      setVoiceStatusLanguage(language);
      return;
    }

    if (speakingIndex === index) {
      window.speechSynthesis.cancel();
      setSpeakingIndex(null);
      return;
    }

    window.speechSynthesis.cancel();

    const plainText = content
      .replace(/```([\s\S]*?)```/g, "$1")
      .replace(/!\[.*?\]\(.*?\)/g, "")
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      .replace(/[*_~`#>]/g, "");
    const utterance = new window.SpeechSynthesisUtterance(plainText);
    utterance.lang = languages[language].speech;
    utterance.onend = () => setSpeakingIndex(null);
    utterance.onerror = (event) => {
      setSpeakingIndex(null);
      if (event.error !== "canceled" && event.error !== "interrupted") {
        setVoiceStatus(t.speechOutputError);
        setVoiceStatusLanguage(language);
      }
    };

    setVoiceStatus("");
    setSpeakingIndex(index);
    window.speechSynthesis.speak(utterance);
  };

  const composerStatus =
    voiceStatusLanguage === language && voiceStatus
      ? voiceStatus
      : speechRecognitionSupported
        ? t.composerHint
        : t.voiceInputUnsupported;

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

                      <div className="source-chips">
                        {message.sources.map((source, sourceIndex) => (
                          <span
                            className="source-chip"
                            key={`${source.filename}-${source.page}-${sourceIndex}`}
                            title={`${source.filename} — page ${source.page}`}
                          >
                            <Icon name="file" size={12} />
                            <span className="source-name">{source.filename}</span>
                            <span className="source-page">{t.pageShort} {source.page}</span>
                          </span>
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
                        onSpeak={() => toggleSpeechOutput(message.content, index)}
                        isSpeaking={speakingIndex === index}
                        speechOutputSupported={speechOutputSupported}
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
            {composerStatus}
          </span>

          <div className="composer-actions">
            <button
              type="button"
              className={`voice-button ${isListening ? "is-listening" : ""}`}
              disabled={disabled || isAsking || !speechRecognitionSupported}
              onClick={toggleVoiceInput}
              title={
                speechRecognitionSupported
                  ? isListening
                    ? t.stopListening
                    : t.startListening
                  : t.voiceInputUnsupported
              }
              aria-label={isListening ? t.stopListening : t.startListening}
              aria-pressed={isListening}
            >
              <Icon name={isListening ? "stop" : "mic"} size={16} />
            </button>

            <button
              type="submit"
              className="send-button"
              disabled={!draft.trim() || disabled || isAsking}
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
