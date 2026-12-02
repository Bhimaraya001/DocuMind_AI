export default function HomePage() {
  return (
    <main className="min-h-screen flex items-center justify-center bg-slate-50 px-4 py-12">
      <section className="w-full max-w-2xl rounded-2xl border border-slate-200 bg-white p-8 sm:p-12 text-center shadow-sm">
        <span className="inline-block rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold tracking-wide text-indigo-700">
          Phase 4 Setup Ready
        </span>
        <h1 className="mt-4 text-2xl sm:text-4xl font-bold tracking-tight text-slate-900">
          DocuMind AI – Intelligent Document Analysis
        </h1>
        <p className="mt-3 text-sm sm:text-base text-slate-600">
          React, Vite, and Tailwind CSS workspace initialized. Upload, library, and RAG chat modules will be added in upcoming milestones.
        </p>
      </section>
    </main>
  );
}
