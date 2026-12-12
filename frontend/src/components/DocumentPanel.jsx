import { useRef, useState } from "react";

import Icon from "./Icons";
import { formatBytes } from "../lib/format";

export default function DocumentPanel({
  t,
  documents,
  selected,
  onToggle,
  onSelectAll,
  onClearSelection,
  onUpload,
  onDelete,
  onReindex,
  upload,
  busyFilename,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const selectedSet = new Set(selected);
  const indexedCount = documents.filter((item) => item.indexed).length;

  const pickFiles = (fileList) => {
    const files = Array.from(fileList || []).filter((file) =>
      file.name.toLowerCase().endsWith(".pdf"),
    );

    if (files.length) {
      onUpload(files);
    }
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setDragging(false);
    pickFiles(event.dataTransfer.files);
  };

  return (
    <aside className="panel documents-panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">{t.library}</span>
          <h2>{t.yourDocuments}</h2>
        </div>

        <span className="count-pill" title={t.indexedTotal}>
          {indexedCount}/{documents.length}
        </span>
      </div>

      <button
        type="button"
        className={`dropzone ${dragging ? "is-dragging" : ""} ${
          upload.busy ? "is-busy" : ""
        }`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
      >
        <span className="dropzone-icon">
          <Icon name="upload" size={20} />
        </span>

        <strong>{t.dropPdfs}</strong>
        <span>{t.browseFiles}</span>

        {upload.busy && (
          <span className="upload-progress">
            <span
              className="upload-progress-bar"
              style={{ width: `${upload.progress}%` }}
            />
            <span className="upload-progress-label">
              {t.uploadingAndIndexing} {upload.progress}%
            </span>
          </span>
        )}
      </button>

      <input
        ref={inputRef}
        type="file"
        accept=".pdf,application/pdf"
        multiple
        hidden
        onChange={(event) => {
          pickFiles(event.target.files);
          event.target.value = "";
        }}
      />

      {upload.message && (
        <div className={`notice ${upload.tone || "info"}`}>
          <Icon
            name={upload.tone === "error" ? "alert" : upload.tone === "success" ? "check" : "spark"}
            size={15}
          />
          <span>{upload.message}</span>
        </div>
      )}

      <div className="list-toolbar">
        <span>
          <strong>{selected.length}</strong> {t.selected}
        </span>

        <div className="toolbar-actions">
          <button type="button" onClick={onSelectAll} disabled={!indexedCount}>
            {t.selectAll}
          </button>
          <button
            type="button"
            onClick={onClearSelection}
            disabled={!selected.length}
          >
            {t.clear}
          </button>
        </div>
      </div>

      <div className="document-list">
        {documents.length === 0 ? (
          <div className="empty-documents">
            <span className="empty-icon">
              <Icon name="book" size={24} />
            </span>
            <p>{t.noPdfs}</p>
            <span>{t.uploadDocumentsPrompt}</span>
          </div>
        ) : (
          documents.map((document) => {
            const isSelected = selectedSet.has(document.filename);
            const isBusy = busyFilename === document.filename;

            return (
              <article
                key={document.filename}
                className={`document-card ${isSelected ? "is-selected" : ""} ${
                  document.indexed ? "" : "is-unindexed"
                }`}
              >
                <button
                  type="button"
                  className="doc-check"
                  aria-pressed={isSelected}
                  aria-label={`${t.selectDocument}: ${document.filename}`}
                  onClick={() => onToggle(document.filename)}
                >
                  {isSelected ? <Icon name="check" size={12} strokeWidth={2.6} /> : null}
                </button>

                <button
                  type="button"
                  className="doc-main"
                  onClick={() => onToggle(document.filename)}
                >
                  <span className="doc-name" title={document.filename}>
                    {document.filename}
                  </span>

                  <span className="doc-meta">
                    <span>{document.pages || 0} {t.pages}</span>
                    <span>{document.chunks || 0} {t.chunks}</span>
                    <span>{formatBytes(document.size_bytes)}</span>
                  </span>

                  {!document.indexed && (
                    <span className="doc-warning">
                      {t.notIndexed}
                    </span>
                  )}
                </button>

                <div className="doc-actions">
                  <button
                    type="button"
                    className="icon-btn"
                    title={t.reindex}
                    aria-label={`${t.reindex}: ${document.filename}`}
                    disabled={isBusy}
                    onClick={() => onReindex(document.filename)}
                  >
                    <Icon name="refresh" size={14} className={isBusy ? "spin" : ""} />
                  </button>

                  <button
                    type="button"
                    className="icon-btn danger"
                    title={t.delete}
                    aria-label={`${t.delete}: ${document.filename}`}
                    onClick={() => onDelete(document.filename)}
                  >
                    <Icon name="trash" size={14} />
                  </button>
                </div>
              </article>
            );
          })
        )}
      </div>

      <p className="panel-hint">
        <Icon name="layers" size={14} />
        {t.selectedDocumentsOnly}
      </p>
    </aside>
  );
}
