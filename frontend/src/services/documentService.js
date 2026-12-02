const rawBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
export const API_BASE_URL = rawBaseUrl.replace(/\/+$/, "");

export async function parseApiError(response, fallbackMessage) {
  let message = `${fallbackMessage} (HTTP ${response.status})`;
  try {
    const errBody = await response.json();
    if (errBody?.detail) {
      message = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
    }
  } catch {
    // Keep HTTP status fallback when response body is not JSON
  }
  return new Error(message);
}

/**
 * Fetch all uploaded documents from GET /api/v1/documents.
 * Matches backend DocumentListResponse: { total: number, documents: DocumentResponse[] }.
 */
export async function fetchDocuments({ signal } = {}) {
  const response = await fetch(`${API_BASE_URL}/api/v1/documents`, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
    signal,
  });

  if (!response.ok) {
    throw await parseApiError(response, "Failed to load documents");
  }

  const data = await response.json();
  const documents = Array.isArray(data?.documents) ? data.documents : [];
  const total = typeof data?.total === "number" ? data.total : documents.length;

  return { total, documents };
}

/**
 * Upload a PDF or DOCX file via POST /api/v1/documents/upload using FormData (`file`).
 * Returns backend DocumentResponse.
 */
export async function uploadDocument(file) {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/api/v1/documents/upload`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    throw await parseApiError(response, "Failed to upload document");
  }

  return response.json();
}

/**
 * Delete a document by ID via DELETE /api/v1/documents/{doc_id}.
 */
export async function deleteDocument(docId) {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/documents/${encodeURIComponent(docId)}`,
    {
      method: "DELETE",
      headers: {
        Accept: "application/json",
      },
    }
  );

  if (!response.ok) {
    throw await parseApiError(response, "Failed to delete document");
  }

  return response.json();
}
