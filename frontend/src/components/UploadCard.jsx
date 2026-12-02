import { useRef, useState } from "react";
import { uploadDocument } from "../services/documentService.js";
import { UploadCloudIcon } from "./Icons.jsx";

const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".doc"];
const MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024;

function validateSelectedFile(file) {
  if (!file) {
    return "No file selected.";
  }
  const lowerName = (file.name || "").toLowerCase();
  const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
  if (!hasValidExt) {
    return "Unsupported file type. Only .pdf and .docx files are allowed.";
  }
  if (file.size > MAX_FILE_SIZE_BYTES) {
    return "File exceeds the 25 MB upload limit.";
  }
  return "";
}

export default function UploadCard({ onUploadSuccess }) {
  const fileInputRef = useRef(null);
  const inFlightRef = useRef(false);

  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [activeFilename, setActiveFilename] = useState("");
  const [statusFeedback, setStatusFeedback] = useState(null);

  async function handleFileUpload(file) {
    if (!file || inFlightRef.current) {
      return;
    }

    const validationError = validateSelectedFile(file);
    if (validationError) {
      setStatusFeedback({ type: "error", message: validationError });
      return;
    }

    inFlightRef.current = true;
    setUploading(true);
    setActiveFilename(file.name);
    setStatusFeedback(null);

    try {
      const result = await uploadDocument(file);

      if (result.status === "failed") {
        setStatusFeedback({
          type: "error",
          message:
            result.error_message ||
            `Uploaded '${result.filename}', but processing failed on the server.`,
        });
      } else {
        const pageLabel =
          result.total_pages === 1 ? "1 page" : `${result.total_pages ?? 0} pages`;
        setStatusFeedback({
          type: "success",
          message: `'${result.filename}' uploaded (${pageLabel}, status: ${result.status}).`,
        });
      }

      onUploadSuccess?.(result);
    } catch (err) {
      setStatusFeedback({
        type: "error",
        message: err?.message || "Document upload failed.",
      });
    } finally {
      inFlightRef.current = false;
      setUploading(false);
      setActiveFilename("");
    }
  }

  function handleInputChange(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) {
      handleFileUpload(file);
    }
  }

  function handleDragOver(event) {
    event.preventDefault();
    if (!uploading) {
      setIsDragging(true);
    }
  }

  function handleDragLeave(event) {
    event.preventDefault();
    setIsDragging(false);
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    if (uploading) {
      return;
    }
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      handleFileUpload(file);
    }
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Upload Document
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Add digital PDFs, scanned documents, or Word files to your workspace.
          </p>
        </div>

        <div className="flex items-center gap-1.5">
          <span className="rounded-md border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-700">
            PDF
          </span>
          <span className="rounded-md border border-blue-200 bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-blue-700">
            DOCX
          </span>
        </div>
      </div>

      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.docx,.doc"
        onChange={handleInputChange}
        disabled={uploading}
        className="hidden"
        aria-label="Choose PDF or DOCX file"
      />

      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`mt-4 flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors ${
          isDragging
            ? "border-indigo-500 bg-indigo-50/50"
            : "border-slate-300 bg-slate-50/70 hover:border-indigo-400 hover:bg-indigo-50/30"
        } ${uploading ? "cursor-wait opacity-75" : ""}`}
      >
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
          <UploadCloudIcon className="h-7 w-7" />
        </div>

        <p className="mt-3 text-sm font-medium text-slate-800">
          {uploading
            ? `Uploading and indexing "${activeFilename}"...`
            : "Drag and drop your PDF or DOCX file here"}
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Supports native PDFs, OCR-scanned PDFs, and .docx documents up to 25 MB
        </p>

        {uploading ? (
          <div className="mt-4 w-full max-w-xs" role="status" aria-live="polite">
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
              <div className="h-full w-2/3 rounded-full bg-indigo-600" />
            </div>
            <p className="mt-1.5 text-xs font-medium text-indigo-700">
              Parsing text and indexing vectors...
            </p>
          </div>
        ) : (
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Browse Files
          </button>
        )}
      </div>

      {statusFeedback && (
        <div
          role={statusFeedback.type === "error" ? "alert" : "status"}
          className={`mt-3 flex items-start justify-between gap-3 rounded-xl border px-3.5 py-2.5 text-xs ${
            statusFeedback.type === "error"
              ? "border-rose-200 bg-rose-50 text-rose-800"
              : "border-emerald-200 bg-emerald-50 text-emerald-800"
          }`}
        >
          <p className="font-medium">{statusFeedback.message}</p>
          <button
            type="button"
            onClick={() => setStatusFeedback(null)}
            className="shrink-0 font-semibold opacity-75 hover:opacity-100"
          >
            Dismiss
          </button>
        </div>
      )}
    </section>
  );
}
