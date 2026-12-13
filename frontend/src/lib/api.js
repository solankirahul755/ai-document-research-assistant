const configuredBase = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

export const API_URL = configuredBase;

function extractError(response, text) {
  try {
    const data = JSON.parse(text);

    if (typeof data?.detail === "string") {
      return data.detail;
    }

    if (Array.isArray(data?.detail)) {
      return data.detail.map((item) => item.msg).join(", ");
    }

    return data?.error || `Request failed (${response.status})`;
  } catch {
    return text || `Request failed (${response.status})`;
  }
}

async function request(path, options = {}) {
  let response;

  try {
    response = await fetch(`${API_URL}${path}`, options);
  } catch {
    throw new Error(
      "Cannot reach the API. Start the backend with: uvicorn app.main:app --reload",
    );
  }

  const text = await response.text();

  if (!response.ok) {
    throw new Error(extractError(response, text));
  }

  if (!text) {
    return null;
  }

  try {
    return JSON.parse(text);
  } catch {
    return { message: text };
  }
}

export function fetchDocuments() {
  return request("/api/documents");
}

export function fetchHealth() {
  return request("/api/health");
}

export function deleteDocument(filename) {
  return request(`/api/documents/${encodeURIComponent(filename)}`, {
    method: "DELETE",
  });
}

export function reindexDocument(filename) {
  return request(
    `/api/documents/${encodeURIComponent(filename)}/reindex`,
    { method: "POST" },
  );
}

export function askQuestion({
  question,
  filenames,
  filename,
  sessionId,
  responseLanguage = "en",
  topK = 6,
}) {
  return request("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      filenames,
      filename,
      session_id: sessionId,
      response_language: responseLanguage,
      top_k: topK,
    }),
  });
}

export function transcribeAudio(audioBlob, responseLanguage = "en") {
  const formData = new FormData();
  const extension = audioBlob.type.split("/")[1]?.split(";")[0] || "webm";

  formData.append("audio", audioBlob, `voice.${extension}`);
  formData.append("response_language", responseLanguage);

  return request("/api/transcribe", {
    method: "POST",
    body: formData,
  });
}

export function fetchHistory(sessionId) {
  return request(`/api/history/${encodeURIComponent(sessionId)}`);
}

export function clearHistory(sessionId) {
  return request(`/api/history/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}

/**
 * Upload several PDFs with real progress reporting.
 * Uses XHR because fetch does not expose upload progress yet.
 */
export function uploadDocuments(files, onProgress) {
  return new Promise((resolve, reject) => {
    const formData = new FormData();

    files.forEach((file) => formData.append("files", file));

    const xhr = new XMLHttpRequest();

    xhr.open("POST", `${API_URL}/api/upload`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onerror = () => {
      reject(
        new Error(
          "Upload failed. Check that the backend is running and try again.",
        ),
      );
    };

    xhr.onload = () => {
      let data;

      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        data = null;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress?.(100);
        resolve(data);
        return;
      }

      reject(
        new Error(
          data?.detail ||
            data?.error ||
            `Upload failed (${xhr.status})`,
        ),
      );
    };

    xhr.send(formData);
  });
}
