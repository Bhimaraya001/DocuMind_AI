import { useCallback, useEffect, useState } from "react";
import { deleteDocument, fetchDocuments } from "../services/documentService.js";
import { TrashIcon } from "./Icons.jsx";

function formatBytes(bytes) {
  if (typeof bytes !== "number" || Number.isNaN(bytes) || bytes < 0) {
    return "0 B";
  }
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(kb < 10 ? 1 : 0)} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
}

function formatTimestamp(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function getStatusBadge(status) {
  switch (status) {
    case "completed":
      return {
        label: "Completed",
        classes: "bg-emerald-50 text-emerald-700",
      };
    case "processing":
      return {
        label: "Processing",
        classes: "bg-amber-50 text-amber-700",
      };
    case "pending":
      return {
        label: "Pending",
        classes: "bg-slate-100 text-slate-700",
      };
    case "failed":
      return {
        label: "Failed",
        classes: "bg-rose-50 text-rose-700",
      };
    default:
      return {
        label: status || "Unknown",
        classes: "bg-slate-100 text-slate-700",
      };
  }
}

export default function RecentDocuments({
  refreshKey = 0,
  selectedDocumentId = "",
  onSelectDocument,
  onDocumentsLoaded,
}) {
  const [documents, setDocuments] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [actionMessage, setActionMessage] = useState(null);

  const loadDocuments = useCallback(async (signal) => {
    setLoading(true);
    setError("");
    try {
      const result = await fetchDocuments({ signal });
      setDocuments(result.documents);
      setTotal(result.total);
      onDocumentsLoaded?.(result.documents);
    } catch (err) {
      if (err?.name === "AbortError") {
        return;
      }
      setError(err?.message || "Unable to load documents from the backend.");
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, [onDocumentsLoaded]);

  useEffect(() => {
    const controller = new AbortController();
    loadDocuments(controller.signal);
    return () => controller.abort();
  }, [loadDocuments, refreshKey]);

  async function handleConfirmDelete(doc) {
    if (deletingId) {
      return;
    }

    setDeletingId(doc.id);
    setActionMessage(null);
    try {
      await deleteDocument(doc.id);
      setConfirmDeleteId(null);
      setActionMessage({
        type: "success",
        message: `Deleted '${doc.filename}'.`,
      });
      await loadDocuments();
    } catch (err) {
      setActionMessage({
        type: "error",
        message: err?.message || `Failed to delete '${doc.filename}'.`,
      });
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Recent Documents
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Uploaded workspace files indexed for page-level retrieval.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">
            {total} {total === 1 ? "file" : "files"}
          </span>
          <button
            type="button"
            onClick={() => loadDocuments()}
            disabled={loading || Boolean(deletingId)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </div>

      {actionMessage && (
        <div
          role={actionMessage.type === "error" ? "alert" : "status"}
          className={`mt-3 flex items-start justify-between gap-3 rounded-xl border px-3.5 py-2.5 text-xs ${
            actionMessage.type === "error"
              ? "border-rose-200 bg-rose-50 text-rose-800"
              : "border-emerald-200 bg-emerald-50 text-emerald-800"
          }`}
        >
          <p className="font-medium">{actionMessage.message}</p>
          <button
            type="button"
            onClick={() => setActionMessage(null)}
            className="shrink-0 font-semibold opacity-75 hover:opacity-100"
          >
            Dismiss
          </button>
        </div>
      )}

      {loading && (
        <div className="mt-4 space-y-3" role="status" aria-live="polite">
          {[1, 2, 3].map((row) => (
            <div
              key={row}
              className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/60 px-3 py-3"
            >
              <div className="flex items-center gap-3">
                <div className="h-10 w-10 rounded-lg bg-slate-200" />
                <div className="space-y-1.5">
                  <div className="h-3.5 w-44 rounded bg-slate-200" />
                  <div className="h-3 w-28 rounded bg-slate-200" />
                </div>
              </div>
              <div className="h-5 w-16 rounded-full bg-slate-200" />
            </div>
          ))}
        </div>
      )}

      {!loading && error && (
        <div
          role="alert"
          className="mt-4 flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 sm:flex-row sm:items-center sm:justify-between"
        >
          <div>
            <p className="font-medium">Could not load documents</p>
            <p className="mt-0.5 text-xs text-rose-700">{error}</p>
          </div>
          <button
            type="button"
            onClick={() => loadDocuments()}
            className="shrink-0 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 transition-colors hover:bg-rose-100"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && documents.length === 0 && (
        <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 py-8 text-center">
          <p className="text-sm font-medium text-slate-700">
            No documents uploaded yet
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Uploaded PDF or DOCX files will appear here once indexed.
          </p>
        </div>
      )}

      {!loading && !error && documents.length > 0 && (
        <ul className="mt-4 divide-y divide-slate-100">
          {documents.map((doc) => {
            const rawType = (doc.file_type || "file").toUpperCase();
            const isPdf = rawType.includes("PDF");
            const badgeLabel = isPdf ? "PDF" : rawType === "DOCX" ? "DOCX" : rawType;
            const statusBadge = getStatusBadge(doc.status);
            const displayTime = formatTimestamp(doc.updated_at || doc.created_at);
            const pageLabel =
              doc.total_pages === 1 ? "1 page" : `${doc.total_pages ?? 0} pages`;
            const isConfirming = confirmDeleteId === doc.id;
            const isDeletingThis = deletingId === doc.id;

            return (
              <li
                key={doc.id}
                className="flex flex-col gap-3 py-3.5 first:pt-1 last:pb-1 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <span
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border text-[11px] font-bold ${
                      isPdf
                        ? "border-rose-200 bg-rose-50 text-rose-700"
                        : "border-blue-200 bg-blue-50 text-blue-700"
                    }`}
                  >
                    {badgeLabel}
                  </span>

                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900">
                      {doc.filename}
                    </p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {pageLabel} &middot; {formatBytes(doc.file_size_bytes)}
                      {displayTime ? ` · ${displayTime}` : ""}
                    </p>
                    {doc.status === "failed" && doc.error_message && (
                      <p className="mt-0.5 truncate text-xs text-rose-600">
                        {doc.error_message}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 sm:shrink-0">
                  <span
                    className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${statusBadge.classes}`}
                  >
                    {statusBadge.label}
                  </span>

                  {onSelectDocument && doc.status === "completed" && !isConfirming && (
                    <button
                      type="button"
                      disabled={Boolean(deletingId)}
                      onClick={() => onSelectDocument(doc.id)}
                      className={`rounded-lg border px-2 py-1 text-xs font-medium transition-colors ${
                        selectedDocumentId === doc.id
                          ? "border-indigo-300 bg-indigo-50 text-indigo-700"
                          : "border-slate-200 bg-white text-slate-600 hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-700"
                      }`}
                    >
                      {selectedDocumentId === doc.id ? "Selected" : "Ask"}
                    </button>
                  )}

                  {isConfirming ? (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={Boolean(deletingId)}
                        onClick={() => handleConfirmDelete(doc)}
                        className="rounded-md bg-rose-600 px-2.5 py-1 text-xs font-semibold text-white transition-colors hover:bg-rose-700 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {isDeletingThis ? "Deleting..." : "Confirm"}
                      </button>
                      <button
                        type="button"
                        disabled={Boolean(deletingId)}
                        onClick={() => setConfirmDeleteId(null)}
                        className="rounded-md border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      disabled={Boolean(deletingId)}
                      onClick={() => setConfirmDeleteId(doc.id)}
                      aria-label={`Delete ${doc.filename}`}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-600 transition-colors hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <TrashIcon className="h-3.5 w-3.5" />
                      <span>Delete</span>
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
