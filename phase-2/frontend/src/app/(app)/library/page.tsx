"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, libraryApi, type DocumentItem, type SearchResult, type Subject } from "@/lib/api";

const STATUS_STYLE: Record<string, string> = {
  pending: "bg-slate-100 text-slate-700",
  processing: "bg-amber-50 text-amber-700",
  completed: "bg-emerald-50 text-emerald-700",
  failed: "bg-red-50 text-red-700",
};

function msg(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again.";
}
function size(bytes: number) {
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export default function LibraryPage() {
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [activeSubject, setActiveSubject] = useState<string>("");
  const [newSubject, setNewSubject] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [searchError, setSearchError] = useState<string | null>(null);

  const refreshDocs = useCallback(async () => {
    try {
      setDocs(await libraryApi.documents(activeSubject || undefined));
    } catch (e) {
      setError(msg(e));
    }
  }, [activeSubject]);

  useEffect(() => {
    libraryApi.subjects().then(setSubjects).catch((e) => setError(msg(e)));
  }, []);

  useEffect(() => {
    let cancelled = false;
    libraryApi
      .documents(activeSubject || undefined)
      .then((d) => !cancelled && setDocs(d))
      .catch((e) => !cancelled && setError(msg(e)))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [activeSubject]);

  // Poll while anything is still processing.
  const busy = docs.some((d) => d.status === "pending" || d.status === "processing");
  useEffect(() => {
    if (!busy) return;
    const t = setInterval(refreshDocs, 2500);
    return () => clearInterval(t);
  }, [busy, refreshDocs]);

  async function addSubject(e: React.FormEvent) {
    e.preventDefault();
    if (!newSubject.trim()) return;
    setError(null);
    try {
      const s = await libraryApi.createSubject(newSubject.trim());
      setSubjects((prev) => [...prev, s]);
      setActiveSubject(s.id);
      setNewSubject("");
    } catch (err) {
      setError(msg(err));
    }
  }

  async function removeSubject(id: string) {
    if (!confirm("Delete this subject? Its documents will stay in your library.")) return;
    try {
      await libraryApi.deleteSubject(id);
      setSubjects((prev) => prev.filter((s) => s.id !== id));
      if (activeSubject === id) setActiveSubject("");
    } catch (err) {
      setError(msg(err));
    }
  }

  async function onFiles(files: FileList | null) {
    if (!files?.length) return;
    setError(null);
    setUploading(true);
    for (const f of Array.from(files)) {
      try {
        await libraryApi.upload(f, activeSubject || undefined);
      } catch (err) {
        setError(`${f.name}: ${msg(err)}`);
      }
    }
    setUploading(false);
    if (fileInput.current) fileInput.current.value = "";
    refreshDocs();
  }

  async function remove(id: string) {
    if (!confirm("Delete this document and its processed data?")) return;
    try {
      await libraryApi.deleteDocument(id);
      setDocs((prev) => prev.filter((d) => d.id !== id));
    } catch (err) {
      setError(msg(err));
    }
  }

  async function retry(id: string) {
    try {
      await libraryApi.retryDocument(id);
      refreshDocs();
    } catch (err) {
      setError(msg(err));
    }
  }

  async function runSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setSearchError(null);
    try {
      setResults((await libraryApi.search(query.trim(), activeSubject || undefined)).results);
    } catch (err) {
      setResults(null);
      setSearchError(msg(err));
    } finally {
      setSearching(false);
    }
  }

  const chip = (id: string, label: string) => (
    <button
      key={id || "all"}
      onClick={() => setActiveSubject(id)}
      className={`rounded-full border px-3.5 py-1.5 text-sm font-medium transition ${
        activeSubject === id ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-300 bg-white text-slate-700 hover:border-indigo-300"
      }`}
    >
      {label}
    </button>
  );

  return (
    <div>
      <h1 className="text-2xl font-semibold">My Library</h1>
      <p className="mt-1 text-slate-600">Organise subjects and upload the PDFs and Word files you study from.</p>

      {error && (
        <p role="alert" className="mt-5 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
      )}

      <section className="mt-6">
        <div className="flex flex-wrap items-center gap-2" aria-label="Subjects">
          {chip("", "All documents")}
          {subjects.map((s) => chip(s.id, s.name))}
        </div>
        <form onSubmit={addSubject} className="mt-3 flex max-w-md gap-2">
          <input
            value={newSubject}
            onChange={(e) => setNewSubject(e.target.value)}
            placeholder="New subject, e.g. Operating Systems"
            maxLength={200}
            className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-200"
          />
          <button className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700">Add</button>
        </form>
        {activeSubject && (
          <button onClick={() => removeSubject(activeSubject)} className="mt-2 text-xs text-slate-500 hover:text-red-600">
            Delete selected subject
          </button>
        )}
      </section>

      <section className="mt-6">
        <label
          className="flex cursor-pointer flex-col items-center rounded-2xl border-2 border-dashed border-slate-300 bg-white px-6 py-10 text-center transition hover:border-indigo-400"
        >
          <span className="font-medium">{uploading ? "Uploading…" : "Click to upload PDF or DOCX files"}</span>
          <span className="mt-1 text-xs text-slate-500">
            Up to 25 MB each{activeSubject ? " · added to the selected subject" : " · not assigned to a subject"}. Scanned image-only PDFs are not supported.
          </span>
          <input
            ref={fileInput}
            type="file"
            multiple
            accept=".pdf,.docx"
            disabled={uploading}
            onChange={(e) => onFiles(e.target.files)}
            className="sr-only"
            data-testid="file-input"
          />
        </label>
      </section>

      <section className="mt-6">
        <h2 className="text-sm font-semibold text-slate-700">Documents</h2>
        {loading ? (
          <p className="mt-3 text-sm text-slate-500">Loading…</p>
        ) : docs.length === 0 ? (
          <p className="mt-3 rounded-xl bg-white p-6 text-sm text-slate-500">
            No documents here yet. Upload your first study material above.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-200 rounded-2xl border border-slate-200 bg-white">
            {docs.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center gap-3 px-4 py-3" data-testid="doc-row">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{d.filename}</p>
                  <p className="text-xs text-slate-500">
                    {d.file_type.toUpperCase()} · {size(d.file_size)}
                    {d.page_count ? ` · ${d.page_count} pages` : ""}
                  </p>
                  {d.status === "failed" && d.error_message && (
                    <p className="mt-1 text-xs text-red-600">{d.error_message}</p>
                  )}
                </div>
                <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${STATUS_STYLE[d.status]}`} data-testid="doc-status">
                  {d.status === "processing" || d.status === "pending" ? "Processing…" : d.status[0].toUpperCase() + d.status.slice(1)}
                </span>
                {d.status === "failed" && (
                  <button onClick={() => retry(d.id)} className="text-sm font-medium text-indigo-600 hover:underline">Retry</button>
                )}
                <button onClick={() => remove(d.id)} className="text-sm text-slate-500 hover:text-red-600">Delete</button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="mt-10 rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-sm font-semibold">Test your library search</h2>
        <p className="mt-1 text-xs text-slate-500">
          Checks what the AI tutor will be able to find. {activeSubject ? "Searching the selected subject." : "Searching all your documents."}
        </p>
        <form onSubmit={runSearch} className="mt-3 flex gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask about something in your notes…"
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-200"
          />
          <button disabled={searching} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
            {searching ? "Searching…" : "Search"}
          </button>
        </form>
        {searchError && <p role="alert" className="mt-3 text-sm text-red-600">{searchError}</p>}
        {results && results.length === 0 && (
          <p className="mt-4 text-sm text-slate-500">No matching passages. Make sure documents have finished processing.</p>
        )}
        {results && results.length > 0 && (
          <ul className="mt-4 space-y-3" data-testid="search-results">
            {results.map((r) => (
              <li key={r.chunk_id} className="rounded-xl bg-slate-50 p-4">
                <p className="text-xs font-semibold text-indigo-600">
                  {r.document_name}
                  {r.page_number ? ` · page ${r.page_number}` : ""}
                  {r.heading ? ` · ${r.heading}` : ""}
                </p>
                <p className="mt-1 line-clamp-4 text-sm text-slate-700">{r.content}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
