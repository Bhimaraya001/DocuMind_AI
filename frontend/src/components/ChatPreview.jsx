import { useEffect, useRef, useState } from "react";
import { askDocumentQuestion } from "../services/chatService.js";
import { SendIcon, SparklesIcon } from "./Icons.jsx";

function resolveSnippet(citation, sources) {
  if (citation?.snippet) {
    return citation.snippet;
  }
  const match = (sources || []).find(
    (s) =>
      (citation?.chunk_id && s.chunk_id === citation.chunk_id) ||
      (s.filename === citation?.filename && s.page_number === citation?.page_number)
  );
  return match?.text || "";
}

export default function ChatPreview({
  documents = [],
  selectedDocumentId = "",
  onSelectDocument,
}) {
  const inFlightRef = useRef(false);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const [exchanges, setExchanges] = useState([]);

  const completedDocs = documents.filter((d) => d.status === "completed");
  const selectedDoc = documents.find((d) => d.id === selectedDocumentId) || null;
  const canAsk =
    Boolean(selectedDoc) &&
    selectedDoc.status === "completed" &&
    question.trim().length > 0 &&
    !asking;

  useEffect(() => {
    setError("");
  }, [selectedDocumentId]);

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmed = question.trim();

    if (!trimmed || !selectedDoc || selectedDoc.status !== "completed" || inFlightRef.current) {
      return;
    }

    inFlightRef.current = true;
    setAsking(true);
    setError("");

    const pendingId = `${Date.now()}`;
    const docSnapshot = selectedDoc;
    setExchanges((prev) => [
      ...prev,
      {
        id: pendingId,
        documentId: docSnapshot.id,
        documentName: docSnapshot.filename,
        question: trimmed,
        pending: true,
        response: null,
      },
    ]);
    setQuestion("");

    try {
      const response = await askDocumentQuestion({
        documentId: docSnapshot.id,
        question: trimmed,
      });

      setExchanges((prev) =>
        prev.map((item) =>
          item.id === pendingId ? { ...item, pending: false, response } : item
        )
      );
    } catch (err) {
      setExchanges((prev) => prev.filter((item) => item.id !== pendingId));
      setQuestion(trimmed);
      setError(err?.message || "Unable to retrieve an answer for this question.");
    } finally {
      inFlightRef.current = false;
      setAsking(false);
    }
  }

  return (
    <section className="flex h-full flex-col rounded-2xl border border-slate-200 bg-white shadow-xs">
      <div className="border-b border-slate-100 px-5 py-4 sm:px-6">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <SparklesIcon className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                AI Document Chat
              </h2>
              <p className="text-xs text-slate-500">
                Ask grounded questions against a selected document
              </p>
            </div>
          </div>

          {selectedDoc && (
            <span className="max-w-[150px] truncate rounded-md bg-indigo-50 px-2 py-1 text-[11px] font-medium text-indigo-700">
              {selectedDoc.filename}
            </span>
          )}
        </div>

        <div className="mt-3">
          <label
            htmlFor="chat-document-select"
            className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500"
          >
            Target Document
          </label>
          <select
            id="chat-document-select"
            value={selectedDocumentId}
            disabled={asking || documents.length === 0}
            onChange={(e) => onSelectDocument?.(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
          >
            {documents.length === 0 ? (
              <option value="">No uploaded documents available</option>
            ) : (
              <>
                {!selectedDocumentId && (
                  <option value="">Select a document to ask...</option>
                )}
                {documents.map((doc) => (
                  <option
                    key={doc.id}
                    value={doc.id}
                    disabled={doc.status !== "completed"}
                  >
                    {doc.filename} ({doc.total_pages ?? 0}{" "}
                    {doc.total_pages === 1 ? "page" : "pages"}
                    {doc.status !== "completed" ? ` - ${doc.status}` : ""})
                  </option>
                ))}
              </>
            )}
          </select>
        </div>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-5 sm:p-6">
        {completedDocs.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 py-8 text-center">
            <p className="text-sm font-medium text-slate-700">
              No indexed documents ready for chat
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Upload a PDF or DOCX document on the left to ask grounded questions.
            </p>
          </div>
        ) : exchanges.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 py-8 text-center">
            <p className="text-sm font-medium text-slate-700">
              Ask a question about {selectedDoc ? `"${selectedDoc.filename}"` : "your selected document"}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Answers include verified citations with filename, page number, and source snippets.
            </p>
          </div>
        ) : (
          exchanges.map((item) => {
            const resp = item.response;
            const verifiedCitations = (resp?.citations || []).filter(
              (c) => c.is_verified !== false
            );
            const sources = resp?.sources || [];

            return (
              <div key={item.id} className="space-y-3">
                <div className="flex justify-end">
                  <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-indigo-600 px-4 py-2.5 text-sm text-white">
                    <p>{item.question}</p>
                    <p className="mt-1 text-[10px] text-indigo-100">
                      Document: {item.documentName}
                    </p>
                  </div>
                </div>

                <div className="flex justify-start">
                  <div className="w-full max-w-[95%] space-y-3 rounded-2xl rounded-tl-sm border border-slate-200 bg-slate-50 px-4 py-3 text-sm leading-relaxed text-slate-800">
                    {item.pending ? (
                      <div className="space-y-2" role="status" aria-live="polite">
                        <p className="text-xs font-medium text-indigo-700">
                          Searching document passages and generating cited answer...
                        </p>
                        <div className="h-3 w-5/6 rounded bg-slate-200" />
                        <div className="h-3 w-2/3 rounded bg-slate-200" />
                      </div>
                    ) : (
                      <>
                        <p className="whitespace-pre-wrap">{resp?.answer}</p>

                        {verifiedCitations.length > 0 && (
                          <div className="space-y-2 border-t border-slate-200 pt-2.5">
                            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                              Verified Citations ({verifiedCitations.length})
                            </p>
                            <div className="space-y-2">
                              {verifiedCitations.map((citation, idx) => {
                                const snippet = resolveSnippet(citation, sources);
                                return (
                                  <div
                                    key={`${citation.filename}-${citation.page_number}-${idx}`}
                                    className="rounded-lg border border-indigo-200/80 bg-white p-2.5 text-xs"
                                  >
                                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                                      <span className="font-semibold text-indigo-700">
                                        {citation.filename}
                                      </span>
                                      <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[11px] font-medium text-indigo-700">
                                        Page {citation.page_number}
                                      </span>
                                    </div>
                                    {snippet && (
                                      <p className="mt-1.5 line-clamp-3 text-[11px] leading-relaxed text-slate-600">
                                        &ldquo;{snippet}&rdquo;
                                      </p>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        )}

                        {verifiedCitations.length === 0 && resp?.validation_status === "no_sources" && (
                          <p className="border-t border-slate-200 pt-2 text-xs text-slate-500">
                            No matching passages were retrieved from this document.
                          </p>
                        )}
                      </>
                    )}
                  </div>
                </div>
              </div>
            );
          })
        )}

        {error && (
          <div
            role="alert"
            className="flex items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800"
          >
            <p className="font-medium">{error}</p>
            <button
              type="button"
              onClick={() => setError("")}
              className="shrink-0 font-semibold opacity-75 hover:opacity-100"
            >
              Dismiss
            </button>
          </div>
        )}
      </div>

      <form
        onSubmit={handleSubmit}
        className="border-t border-slate-100 p-4 sm:px-6"
      >
        <div className="flex items-center gap-2 rounded-xl border border-slate-300 bg-slate-50 px-3 py-2 focus-within:border-indigo-500 focus-within:bg-white">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            disabled={asking || !selectedDoc || selectedDoc.status !== "completed"}
            placeholder={
              selectedDoc && selectedDoc.status === "completed"
                ? `Ask a question about ${selectedDoc.filename}...`
                : "Select a completed document to ask a question..."
            }
            aria-label="Ask a question input"
            className="w-full bg-transparent text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={!canAsk}
            aria-label="Send question"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <SendIcon className="h-4 w-4" />
          </button>
        </div>
      </form>
    </section>
  );
}
