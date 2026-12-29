"use client";

/* ============================================
   EduMentorAI — Document Library (/documents)
   Uses existing /api/v1/teaching/documents APIs.
   Student-friendly labels only — zero internal details.
   ============================================ */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import Header from "@/components/dashboard/Header";
import GeneratedLibrarySection from "@/components/documents/GeneratedLibrarySection";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import { useToast } from "@/components/ui/Toast";
import {
  deleteTeachingDocument,
  listTeachingDocuments,
  retryDocumentProcessing,
  uploadTeachingDocument,
  type TeachingDocument,
} from "@/lib/api/teaching";

const STATUS_META: Record<
  TeachingDocument["status"],
  { label: string; badge: string }
> = {
  uploaded: {
    label: "Uploaded",
    badge: "bg-slate-100 text-slate-700 dark:bg-white/10 dark:text-slate-200",
  },
  queued: {
    label: "Preparing",
    badge: "bg-amber-100 text-amber-800 dark:bg-[#d4af37]/15 dark:text-[#f9d976]",
  },
  processing: {
    label: "Analyzing",
    badge: "bg-amber-100 text-amber-800 dark:bg-[#d4af37]/15 dark:text-[#f9d976]",
  },
  ocr_required: {
    label: "Reading pages",
    badge: "bg-amber-100 text-amber-800 dark:bg-[#d4af37]/15 dark:text-[#f9d976]",
  },
  embedding: {
    label: "Organizing",
    badge: "bg-amber-100 text-amber-800 dark:bg-[#d4af37]/15 dark:text-[#f9d976]",
  },
  ready: {
    label: "Ready to learn",
    badge: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  },
  failed: {
    label: "Needs retry",
    badge: "bg-danger-50 text-danger-600 dark:bg-danger-950/60 dark:text-danger-400",
  },
};

const INTERNAL_ERR_RE =
  /nvidia|nemotron|mistral|groq|gemini|jina|mithi|whisper|tesseract|pymupdf|pgvector|embedding|api[_\s]?key|ocr\s*4|d:\\|\/app\/|traceback|sqlalchemy/i;

function friendlyDocError(raw?: string | null): string {
  if (!raw) return "We couldn't finish reading this document. You can retry below or upload a clearer copy.";
  if (INTERNAL_ERR_RE.test(raw)) {
    return "We couldn't finish reading this document. Please try again or upload a clearer copy.";
  }
  return raw;
}

function formatFileType(mime: string): string {
  if (mime.includes("pdf")) return "PDF";
  if (mime.includes("wordprocessingml") || mime.includes("msword")) return "DOCX";
  if (mime.includes("presentationml") || mime.includes("powerpoint")) return "PPTX";
  if (mime.includes("text/plain")) return "TXT";
  if (mime.includes("image/png")) return "PNG Image";
  if (mime.includes("image/jpeg") || mime.includes("image/jpg")) return "JPG Image";
  return "Document";
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return "—";
  }
}

export default function DocumentsPage() {
  const { addToast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [docs, setDocs] = useState<TeachingDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "ready" | "processing" | "failed">("all");
  const [confirmDeleteDoc, setConfirmDeleteDoc] = useState<TeachingDocument | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listTeachingDocuments();
      setDocs(res.documents || []);
    } catch (err) {
      setError(
        err instanceof Error && !INTERNAL_ERR_RE.test(err.message)
          ? err.message
          : "Could not load your study library. Please try again."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    listTeachingDocuments()
      .then((res) => {
        if (!cancelled) {
          setDocs(res.documents || []);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error && !INTERNAL_ERR_RE.test(err.message)
              ? err.message
              : "Could not load your study library. Please try again."
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const filteredDocs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return docs.filter((doc) => {
      if (statusFilter === "ready" && doc.status !== "ready") return false;
      if (statusFilter === "failed" && doc.status !== "failed") return false;
      if (
        statusFilter === "processing" &&
        !["uploaded", "queued", "processing", "ocr_required", "embedding"].includes(doc.status)
      ) {
        return false;
      }
      if (!q) return true;
      const inTitle = doc.title.toLowerCase().includes(q);
      const inTopics = (doc.structure_json?.topics || []).some((t) =>
        t.toLowerCase().includes(q)
      );
      const inChapters = (doc.structure_json?.chapters || []).some((c) =>
        c.toLowerCase().includes(q)
      );
      return inTitle || inTopics || inChapters;
    });
  }, [docs, search, statusFilter]);

  async function handleFileUpload(file: File | null | undefined) {
    if (!file) return;
    setUploading(true);
    try {
      const uploaded = await uploadTeachingDocument(file);
      addToast(
        "success",
        uploaded.is_duplicate
          ? `"${uploaded.title}" is already in your library.`
          : `"${uploaded.title}" uploaded and organized.`
      );
      await loadDocuments();
    } catch (err) {
      addToast(
        "error",
        err instanceof Error && !INTERNAL_ERR_RE.test(err.message)
          ? err.message
          : "Upload failed. Please check the file format and try again."
      );
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleRetry(doc: TeachingDocument) {
    setBusyId(doc.id);
    try {
      await retryDocumentProcessing(doc.id);
      addToast("success", `Re-analyzing "${doc.title}".`);
      await loadDocuments();
    } catch {
      addToast("error", "Could not retry right now. Please try again.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleConfirmDelete() {
    if (!confirmDeleteDoc) return;
    const target = confirmDeleteDoc;
    setBusyId(target.id);
    try {
      await deleteTeachingDocument(target.id);
      setDocs((prev) => prev.filter((d) => d.id !== target.id));
      addToast("success", `Removed "${target.title}" from your library.`);
      setConfirmDeleteDoc(null);
    } catch {
      addToast("error", "Could not remove this document. Please try again.");
    } finally {
      setBusyId(null);
    }
  }

  const readyCount = docs.filter((d) => d.status === "ready").length;
  const scannedCount = docs.filter((d) => d.ocr_used).length;

  return (
    <>
      <Header title="Documents" />
      <div className="px-4 md:px-8 py-6 md:py-8 max-w-7xl mx-auto space-y-8 stagger-in">
        {/* Hero Header */}
        <section className="rounded-[2.5rem] glass-luxury gold-mesh-hero p-6 md:p-8 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-2 max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#b8921f] dark:text-[#d4af37]">
              Study Library
            </p>
            <h2 className="font-serif text-3xl md:text-4xl font-semibold text-surface-900 dark:text-white tracking-tight">
              Your Notes, Textbooks &amp; Slides
            </h2>
            <p className="text-sm text-surface-600 dark:text-slate-300 leading-relaxed">
              Upload PDFs, documents, slides, or textbook photos. We organize chapters and topics so you can study directly from your own material.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <div className="glass-luxury rounded-2xl px-5 py-3 text-center min-w-[100px]">
              <p className="text-2xl font-bold text-surface-900 dark:text-white">{docs.length}</p>
              <p className="text-[11px] uppercase tracking-wider text-surface-500 dark:text-slate-400">
                Files
              </p>
            </div>
            <div className="glass-luxury rounded-2xl px-5 py-3 text-center min-w-[100px]">
              <p className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">
                {readyCount}
              </p>
              <p className="text-[11px] uppercase tracking-wider text-surface-500 dark:text-slate-400">
                Ready
              </p>
            </div>
            <div className="glass-luxury rounded-2xl px-5 py-3 text-center min-w-[100px]">
              <p className="text-2xl font-bold text-[#b8921f] dark:text-[#d4af37]">
                {scannedCount}
              </p>
              <p className="text-[11px] uppercase tracking-wider text-surface-500 dark:text-slate-400">
                Scanned
              </p>
            </div>
          </div>
        </section>

        {/* Upload Dropzone */}
        <section
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            void handleFileUpload(e.dataTransfer.files?.[0]);
          }}
          className={`rounded-3xl border-2 border-dashed p-6 md:p-8 transition-all text-center glass-luxury ${
            dragActive
              ? "border-[#d4af37] bg-amber-50/40 dark:bg-[#d4af37]/10"
              : "border-surface-300 dark:border-white/15"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.pptx,.ppt,.txt,.jpg,.jpeg,.png"
            aria-label="Upload study document"
            className="hidden"
            onChange={(e) => void handleFileUpload(e.target.files?.[0])}
          />
          <div className="w-12 h-12 rounded-2xl gold-gradient flex items-center justify-center text-[#0a0e14] mx-auto mb-3 shadow-[0_0_18px_rgba(212,175,55,0.22)]">
            <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.9">
              <path strokeLinecap="round" strokeLinejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5" />
            </svg>
          </div>
          <p className="text-sm font-semibold text-surface-900 dark:text-white">
            {uploading ? "Uploading and reading your file…" : "Drop a study file here or choose from your device"}
          </p>
          <p className="text-xs text-surface-500 dark:text-slate-400 mt-1 mb-4">
            Supports PDF, scanned pages, DOCX, PPTX, TXT, JPG, and PNG. Files stay private to your account.
          </p>
          <Button
            variant="primary"
            isLoading={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="shimmer-btn !text-[#0a0e14] font-semibold !border-0 rounded-full px-6"
          >
            Choose File to Upload
          </Button>
        </section>

        {/* Search & Filter Bar */}
        <section className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
          <div className="relative flex-1 max-w-md">
            <svg
              className="w-4 h-4 text-surface-400 dark:text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth="1.75"
            >
              <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-4.35-4.35m1.35-5.65a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search titles, chapters, or topics…"
              aria-label="Search documents"
              className="w-full pl-10 pr-4 py-2.5 rounded-full text-sm glass-luxury text-surface-900 dark:text-white placeholder:text-surface-400 dark:placeholder:text-slate-500 focus:outline-none focus:border-[#d4af37]/60"
            />
          </div>
          <div className="flex flex-wrap gap-2">
            {(
              [
                ["all", "All"],
                ["ready", "Ready"],
                ["processing", "Reading"],
                ["failed", "Needs retry"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setStatusFilter(key)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-semibold transition-all cursor-pointer border ${
                  statusFilter === key
                    ? "gold-gradient text-[#0a0e14] border-transparent"
                    : "glass-luxury text-surface-600 dark:text-slate-300 border-surface-200 dark:border-white/10 hover:border-[#d4af37]/40"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </section>

        {/* Document List */}
        {loading ? (
          <LoadingSpinner size="md" label="Loading your study library…" className="py-10" />
        ) : error ? (
          <div className="rounded-3xl glass-luxury p-8">
            <ErrorState title="Could not load documents" message={error} onRetry={loadDocuments} />
          </div>
        ) : filteredDocs.length === 0 ? (
          <div className="rounded-3xl glass-luxury p-8">
            <EmptyState
              title={docs.length === 0 ? "Your library is empty" : "No matching documents"}
              message={
                docs.length === 0
                  ? "Upload your first textbook, class notes, or worksheet above to start learning directly from it."
                  : "Try clearing your search or status filter."
              }
            />
          </div>
        ) : (
          <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {filteredDocs.map((doc) => {
              const meta = STATUS_META[doc.status] || STATUS_META.uploaded;
              const chapters = doc.structure_json?.chapters || [];
              const topics = doc.structure_json?.topics || [];
              return (
                <article
                  key={doc.id}
                  className="rounded-3xl glass-luxury glass-luxury-hover p-6 flex flex-col gap-4"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-[#b8921f] dark:text-[#d4af37]">
                        {formatFileType(doc.mime_type)}
                        {doc.page_count > 0 ? ` · ${doc.page_count} page${doc.page_count === 1 ? "" : "s"}` : ""}
                      </p>
                      <h3 className="text-base font-bold text-surface-900 dark:text-white mt-1 line-clamp-2">
                        {doc.title}
                      </h3>
                    </div>
                    <span
                      className={`px-2.5 py-1 rounded-full text-[11px] font-semibold whitespace-nowrap flex-shrink-0 ${meta.badge}`}
                    >
                      {meta.label}
                    </span>
                  </div>

                  <div className="text-xs text-surface-500 dark:text-slate-400 space-y-1">
                    <p>Added {formatDate(doc.created_at)}</p>
                    {doc.ocr_used && (
                      <p className="text-[#9c7a16] dark:text-[#f9d976]">
                        Text read from scanned or image pages
                      </p>
                    )}
                    {chapters.length > 0 && (
                      <p className="line-clamp-1">
                        Chapters: {chapters.slice(0, 3).join(", ")}
                        {chapters.length > 3 ? ` +${chapters.length - 3}` : ""}
                      </p>
                    )}
                    {topics.length > 0 && (
                      <p className="line-clamp-1">
                        {topics.length} topic{topics.length === 1 ? "" : "s"} identified
                      </p>
                    )}
                  </div>

                  {doc.status === "failed" && (
                    <p className="text-xs text-danger-600 dark:text-danger-400 bg-danger-50 dark:bg-danger-950/40 rounded-xl p-2.5">
                      {friendlyDocError(doc.error_message)}
                    </p>
                  )}

                  <div className="mt-auto pt-3 border-t border-surface-200 dark:border-white/[0.08] flex flex-wrap items-center gap-2">
                    {doc.status === "ready" && (
                      <Link
                        href={`/teaching-room?doc=${encodeURIComponent(doc.id)}`}
                        className="flex-1 text-center px-3.5 py-2 rounded-full text-xs font-semibold gold-gradient text-[#0a0e14] hover:opacity-95 transition-opacity"
                      >
                        Open in Studio
                      </Link>
                    )}
                    {doc.status === "failed" && (
                      <Button
                        size="sm"
                        variant="outline"
                        isLoading={busyId === doc.id}
                        onClick={() => void handleRetry(doc)}
                      >
                        Retry Reading
                      </Button>
                    )}
                    <button
                      type="button"
                      disabled={busyId === doc.id}
                      onClick={() => setConfirmDeleteDoc(doc)}
                      className="px-3 py-2 rounded-full text-xs font-medium border border-surface-200 dark:border-white/10 text-surface-600 dark:text-slate-300 hover:border-danger-400 hover:text-danger-600 dark:hover:text-danger-400 transition-colors cursor-pointer disabled:opacity-50"
                    >
                      Remove
                    </button>
                  </div>
                </article>
              );
            })}
          </section>
        )}

        <GeneratedLibrarySection />
      </div>

      {/* Inline Delete Confirmation Modal */}
      {confirmDeleteDoc && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-doc-title"
        >
          <div className="w-full max-w-md rounded-3xl bg-white dark:bg-[#101622] border border-surface-200 dark:border-white/10 p-6 space-y-4 shadow-2xl">
            <h3 id="delete-doc-title" className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
              Remove this document?
            </h3>
            <p className="text-sm text-surface-600 dark:text-slate-300">
              “{confirmDeleteDoc.title}” will be removed from your study library. You can always upload it again later.
            </p>
            <div className="flex justify-end gap-2.5 pt-2">
              <Button variant="ghost" onClick={() => setConfirmDeleteDoc(null)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                isLoading={busyId === confirmDeleteDoc.id}
                onClick={() => void handleConfirmDelete()}
              >
                Remove Document
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
