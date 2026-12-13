import { useEffect, useRef, useState } from "react";

import Icon from "./Icons";
import MarkdownMessage from "./MarkdownMessage";
import { languages } from "../lib/i18n";
import { transcribeAudio } from "../lib/api";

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
  selectedDocuments,
  messages,
  isAsking,
  scopeLabel,
  onSend,
  onNewChat,
  disabled,
}) {
  const [draft, setDraft] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [isStartingVoice, setIsStartingVoice] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState("");
  const [voiceStatusLanguage, setVoiceStatusLanguage] = useState(language);
  const [speakingIndex, setSpeakingIndex] = useState(null);
  const endRef = useRef(null);
  const textareaRef = useRef(null);
  const recorderRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const audioChunksRef = useRef([]);
  const audioTooLargeRef = useRef(false);
  const audioRecordingFailedRef = useRef(false);
  const discardRecordingRef = useRef(false);
  const voiceInputSupported =
    typeof window !== "undefined" &&
    Boolean(window.MediaRecorder && navigator.mediaDevices?.getUserMedia);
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
    window.speechSynthesis?.cancel();
  }, [language]);

  useEffect(
    () => () => {
      discardRecordingRef.current = true;
      if (recorderRef.current?.state === "recording") {
        recorderRef.current.stop();
      }
      mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
      window.speechSynthesis?.cancel();
    },
    [],
  );

  const toggleVoiceInput = () => {
    if (!voiceInputSupported) {
      setVoiceStatus(t.voiceInputUnsupported);
      setVoiceStatusLanguage(language);
      return;
    }

    if (recorderRef.current?.state === "recording") {
      recorderRef.current.stop();
      return;
    }

    setVoiceStatus(t.voiceRequestingMic);
    setVoiceStatusLanguage(language);
    setIsStartingVoice(true);

    navigator.mediaDevices
      .getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      })
      .then((stream) => {
        mediaStreamRef.current = stream;
        audioChunksRef.current = [];
        audioTooLargeRef.current = false;
        audioRecordingFailedRef.current = false;
        discardRecordingRef.current = false;

        const supportedTypes = [
          "audio/webm;codecs=opus",
          "audio/webm",
          "audio/ogg;codecs=opus",
          "audio/ogg",
          "audio/mp4",
        ];
        const mimeType = supportedTypes.find((type) =>
          MediaRecorder.isTypeSupported(type),
        );
        const recorder = new MediaRecorder(
          stream,
          mimeType ? { mimeType } : undefined,
        );
        recorderRef.current = recorder;
        recorder.onstart = () => {
          setIsStartingVoice(false);
          setIsListening(true);
          setVoiceStatus(t.voiceListening);
          setVoiceStatusLanguage(language);
        };
        recorder.ondataavailable = (event) => {
          if (!event.data.size) {
            return;
          }

          audioChunksRef.current.push(event.data);
          const recordedSize = audioChunksRef.current.reduce(
            (total, chunk) => total + chunk.size,
            0,
          );
          if (recordedSize > 10 * 1024 * 1024) {
            audioTooLargeRef.current = true;
            setVoiceStatus(t.voiceAudioTooLarge);
            setVoiceStatusLanguage(language);
            recorder.stop();
          }
        };
        recorder.onerror = () => {
          audioRecordingFailedRef.current = true;
          mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
          mediaStreamRef.current = null;
          recorderRef.current = null;
          setIsStartingVoice(false);
          setIsListening(false);
          setVoiceStatus(t.voiceInputError);
          setVoiceStatusLanguage(language);
        };
        recorder.onstop = async () => {
          mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
          mediaStreamRef.current = null;
          recorderRef.current = null;
          setIsListening(false);

          if (discardRecordingRef.current || audioRecordingFailedRef.current) {
            audioChunksRef.current = [];
            setIsStartingVoice(false);
            return;
          }

          if (audioTooLargeRef.current) {
            setIsStartingVoice(false);
            setIsTranscribing(false);
            return;
          }

          const recording = new Blob(audioChunksRef.current, {
            type: recorder.mimeType || "audio/webm",
          });
          audioChunksRef.current = [];

          if (!recording.size) {
            setIsStartingVoice(false);
            setVoiceStatus(t.voiceNoSpeech);
            setVoiceStatusLanguage(language);
            return;
          }

          setIsTranscribing(true);
          setVoiceStatus(t.voiceTranscribing);
          setVoiceStatusLanguage(language);

          try {
            const result = await transcribeAudio(recording, language);
            const transcript = result.transcript?.trim();

            if (!transcript) {
              setVoiceStatus(t.voiceNoSpeech);
              setVoiceStatusLanguage(language);
              return;
            }

            setDraft((previous) =>
              `${previous.trim()} ${transcript}`.trim(),
            );
            setVoiceStatus(t.voiceCaptured);
            setVoiceStatusLanguage(language);
          } catch (error) {
            setVoiceStatus(error.message || t.voiceInputError);
            setVoiceStatusLanguage(language);
          } finally {
            setIsStartingVoice(false);
            setIsTranscribing(false);
          }
        };
        recorder.start(1000);
      })
      .catch((error) => {
        mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
        mediaStreamRef.current = null;
        recorderRef.current = null;
        audioChunksRef.current = [];
        const message =
          error.name === "NotAllowedError" || error.name === "SecurityError"
            ? t.voicePermissionError
            : error.name === "NotFoundError" ||
                error.name === "DevicesNotFoundError"
              ? t.voiceMicNotFound
              : t.voiceInputError;
        setIsStartingVoice(false);
        setVoiceStatus(message);
        setVoiceStatusLanguage(language);
      });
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
      : voiceInputSupported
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
          disabled={
            disabled || isAsking || isListening || isStartingVoice || isTranscribing
          }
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
              className={`voice-button ${isListening || isStartingVoice ? "is-listening" : ""}`}
              disabled={
                disabled ||
                isAsking ||
                isStartingVoice ||
                isTranscribing ||
                !voiceInputSupported
              }
              onClick={toggleVoiceInput}
              title={
                voiceInputSupported
                  ? isTranscribing
                    ? t.voiceTranscribing
                    : isListening || isStartingVoice
                      ? t.stopListening
                      : t.startListening
                  : t.voiceInputUnsupported
              }
              aria-label={
                isTranscribing
                  ? t.voiceTranscribing
                  : isListening || isStartingVoice
                  ? t.stopListening
                  : t.startListening
              }
              aria-pressed={isListening || isStartingVoice}
            >
              <Icon
                name={isListening || isStartingVoice ? "stop" : "mic"}
                size={16}
              />
            </button>

            <button
              type="submit"
              className="send-button"
              disabled={
                !draft.trim() ||
                disabled ||
                isAsking ||
                isListening ||
                isStartingVoice ||
                isTranscribing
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
