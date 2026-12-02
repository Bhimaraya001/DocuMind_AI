import { API_BASE_URL, parseApiError } from "./documentService.js";

/**
 * Ask a question against a single uploaded document via POST /api/v1/chat/ask.
 *
 * Request (AskRequest):  { document_id: string, question: string, top_k: number }
 * Response (AskResponse): {
 *   document_id, question, answer, citations, rejected_citations,
 *   validation_status, model_used, sources
 * }
 */
export async function askDocumentQuestion({ documentId, question, topK = 5, signal } = {}) {
  const cleanDocId = (documentId || "").trim();
  const cleanQuestion = (question || "").trim();

  if (!cleanDocId) {
    throw new Error("Please select a document before asking a question.");
  }
  if (!cleanQuestion) {
    throw new Error("Please enter a non-empty question.");
  }

  const response = await fetch(`${API_BASE_URL}/api/v1/chat/ask`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({
      document_id: cleanDocId,
      question: cleanQuestion,
      top_k: topK,
    }),
    signal,
  });

  if (!response.ok) {
    throw await parseApiError(response, "Failed to generate answer");
  }

  return response.json();
}
