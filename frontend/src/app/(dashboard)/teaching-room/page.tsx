"use client";

/* ============================================
   EduMentorAI — Phase 2 Teaching Room UI
   Option A: Upload Document (D:\EduMentorAI + RAG)
   Option B: Learn a Topic (Nemotron 3 Ultra)
   3 Modes: Basic Overview, For Exam, Topic Mastery
   3 Languages: English, Hindi, Hinglish
   ============================================ */

import { useState, useEffect, useRef } from "react";
import Header from "@/components/dashboard/Header";
import InteractiveCheckpoints from "@/components/teaching/InteractiveCheckpoints";
import MediaTeacherPanel from "@/components/teaching/MediaTeacherPanel";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import EmptyState from "@/components/ui/EmptyState";
import { useToast } from "@/components/ui/Toast";
import {
  askTeachingQuestion,
  deleteTeachingDocument,
  generateTopicLesson,
  getDocumentStructure,
  getProvidersStatus,
  listTeachingDocuments,
  markLessonCompleted,
  retryDocumentProcessing,
  uploadTeachingDocument,
  type AnswerSource,
  type DocumentSection,
  type LanguageCode,
  type LearningMode,
  type ProviderStatusPayload,
  type SourceCitation,
  type StructuredLesson,
  type TeachingDocument,
} from "@/lib/api/teaching";

type RoomTab = "topic" | "document";

const STATUS_BADGE: Record<TeachingDocument["status"], { label: string; cls: string }> = {
  uploaded: { label: "Uploaded", cls: "bg-surface-200 text-surface-700 dark:bg-surface-800 dark:text-surface-300" },
  queued: { label: "Queued", cls: "bg-surface-200 text-surface-700 dark:bg-surface-800 dark:text-surface-300" },
  processing: { label: "Processing", cls: "bg-primary-100 text-primary-700 dark:bg-primary-950 dark:text-primary-300" },
  ocr_required: { label: "OCR Required", cls: "bg-warning-100 text-warning-700 dark:bg-warning-950 dark:text-warning-300" },
  embedding: { label: "Embedding", cls: "bg-primary-100 text-primary-700 dark:bg-primary-950 dark:text-primary-300" },
  ready: { label: "Ready", cls: "bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300" },
  failed: { label: "Failed", cls: "bg-danger-50 text-danger-600 dark:bg-danger-950 dark:text-danger-400" },
};

const EXAMPLE_TOPICS = [
  "Photosynthesis",
  "Neural Networks",
  "Probability",
  "Newton's Laws",
  "Operating Systems",
];

const MODE_OPTIONS: { value: LearningMode; label: string; desc: string }[] = [
  { value: "basic_overview", label: "Basic Overview", desc: "Clear intro, simple examples & summary" },
  { value: "for_exam", label: "For Exam", desc: "Definitions, formulas, practice & revision" },
  { value: "topic_mastery", label: "Topic Mastery", desc: "Deep concepts, mistakes & applications" },
];

const LANGUAGE_OPTIONS: { value: LanguageCode; label: string }[] = [
  { value: "en", label: "English" },
  { value: "hi", label: "Hindi" },
  { value: "hinglish", label: "Hinglish" },
];

const SOURCE_OPTIONS: { value: AnswerSource; label: string }[] = [
  { value: "document_only", label: "Uploaded Material Only" },
  { value: "general_knowledge", label: "General Knowledge" },
  { value: "hybrid", label: "Combine Both" },
];

export default function TeachingRoomPage() {
  const { addToast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [tab, setTab] = useState<RoomTab>("document");
  const [providerStatus, setProviderStatus] = useState<ProviderStatusPayload | null>(null);

  // Documents state
  const [documents, setDocuments] = useState<TeachingDocument[]>([]);
  const [docsLoading, setDocsLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [selectedDoc, setSelectedDoc] = useState<TeachingDocument | null>(null);
  const [sections, setSections] = useState<DocumentSection[]>([]);

  // Topic & Lesson state
  const [topic, setTopic] = useState("");
  const [mode, setMode] = useState<LearningMode>("basic_overview");
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [answerSource, setAnswerSource] = useState<AnswerSource>("document_only");
  const [examDetails, setExamDetails] = useState("");
  const [generating, setGenerating] = useState(false);
  const [lessonError, setLessonError] = useState<string | null>(null);
  const [activeLessonId, setActiveLessonId] = useState<string | null>(null);
  const [activeLesson, setActiveLesson] = useState<StructuredLesson | null>(null);
  const [lessonSources, setLessonSources] = useState<SourceCitation[]>([]);
  const [lessonProviders, setLessonProviders] = useState<string[]>([]);
  const [lessonCompleted, setLessonCompleted] = useState(false);

  // Q&A state
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [qaError, setQaError] = useState<string | null>(null);
  const [qaAnswer, setQaAnswer] = useState<string | null>(null);
  const [qaSources, setQaSources] = useState<SourceCitation[]>([]);
  const [qaGrounded, setQaGrounded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getProvidersStatus()
      .then((res) => {
        if (!cancelled) setProviderStatus(res);
      })
      .catch(() => {
        // Provider status is non-blocking
      });
    listTeachingDocuments()
      .then((res) => {
        if (!cancelled) setDocuments(res.documents);
      })
      .catch(() => {
        // Keep empty state honestly
      })
      .finally(() => {
        if (!cancelled) setDocsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function refreshDocs() {
    setDocsLoading(true);
    try {
      const res = await listTeachingDocuments();
      setDocuments(res.documents);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Failed to load documents");
    } finally {
      setDocsLoading(false);
    }
  }

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const uploaded = await uploadTeachingDocument(file);
      addToast(
        uploaded.status === "ocr_required" ? "info" : "success",
        uploaded.is_duplicate
          ? "Duplicate document detected — loaded existing record."
          : `Uploaded "${uploaded.title}" (${STATUS_BADGE[uploaded.status].label}).`
      );
      await refreshDocs();
      await handleSelectDocument(uploaded);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleSelectDocument(doc: TeachingDocument) {
    setSelectedDoc(doc);
    setSections([]);
    setQaAnswer(null);
    setQaSources([]);
    try {
      const secs = await getDocumentStructure(doc.id);
      setSections(secs);
    } catch {
      setSections([]);
    }
  }

  async function handleRetry(doc: TeachingDocument) {
    try {
      const updated = await retryDocumentProcessing(doc.id);
      await refreshDocs();
      setSelectedDoc(updated);
      addToast("info", `Processing status: ${STATUS_BADGE[updated.status].label}`);
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Retry failed");
    }
  }

  async function handleDelete(doc: TeachingDocument) {
    try {
      await deleteTeachingDocument(doc.id);
      if (selectedDoc?.id === doc.id) {
        setSelectedDoc(null);
        setSections([]);
      }
      await refreshDocs();
      addToast("success", "Document deleted from D: drive and database.");
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Delete failed");
    }
  }

  async function handleGenerateLesson(overrideTopic?: string, docId?: string | null) {
    const targetTopic = (overrideTopic ?? topic).trim();
    if (!targetTopic) {
      setLessonError("Please enter a topic to generate a lesson.");
      return;
    }
    setGenerating(true);
    setLessonError(null);
    setActiveLesson(null);
    setActiveLessonId(null);
    setLessonCompleted(false);
    setLessonSources([]);

    try {
      const res = await generateTopicLesson({
        topic: targetTopic,
        mode,
        language,
        document_id: docId ?? (tab === "document" ? selectedDoc?.id : null),
        answer_source: docId || (tab === "document" && selectedDoc) ? answerSource : "general_knowledge",
        exam_details: mode === "for_exam" && examDetails.trim() ? examDetails.trim() : null,
      });
      if (!res.success || !res.data.lesson) {
        setLessonError(res.error || "Could not generate lesson.");
        return;
      }
      setActiveLessonId(res.data.lesson_id || null);
      setActiveLesson(res.data.lesson);
      setLessonSources(res.data.sources || []);
      setLessonProviders(res.providers_used || []);
    } catch (err) {
      setLessonError(err instanceof Error ? err.message : "Lesson generation request failed.");
    } finally {
      setGenerating(false);
    }
  }

  async function handleAskQuestion() {
    if (!question.trim()) return;
    setAsking(true);
    setQaError(null);
    setQaAnswer(null);
    setQaSources([]);
    try {
      const res = await askTeachingQuestion({
        question: question.trim(),
        answer_source: answerSource,
        document_ids: selectedDoc ? [selectedDoc.id] : [],
        language,
      });
      if (!res.success) {
        setQaError(res.error || "Question could not be answered.");
        return;
      }
      setQaAnswer(res.data.answer || "");
      setQaSources(res.data.sources || []);
      setQaGrounded(res.grounded);
    } catch (err) {
      setQaError(err instanceof Error ? err.message : "Failed to ask question.");
    } finally {
      setAsking(false);
    }
  }

  async function handleCompleteLesson() {
    if (!activeLessonId) return;
    try {
      await markLessonCompleted(activeLessonId);
      setLessonCompleted(true);
      addToast("success", "Lesson marked as completed!");
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Failed to mark lesson complete.");
    }
  }

  return (
    <>
      <Header title="Teaching Room" />
      <div className="px-4 md:px-6 py-6 md:py-8 max-w-6xl mx-auto space-y-6 animate-fade-in">
        {/* Provider Status Bar */}
        <section className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs text-surface-600 dark:text-surface-400">
            Primary Brain:{" "}
            <strong className="text-surface-900 dark:text-white">
              {providerStatus?.primary_brain || "nvidia/nemotron-3-ultra-550b-a55b"}
            </strong>
          </div>
          <div className="flex flex-wrap gap-2">
            {providerStatus &&
              Object.values(providerStatus.providers).map((p) => (
                <span
                  key={p.provider}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-semibold ${
                    p.configured
                      ? "bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300"
                      : "bg-surface-100 text-surface-500 dark:bg-surface-800 dark:text-surface-400"
                  }`}
                >
                  {p.provider.toUpperCase()}: {p.status}
                </span>
              ))}
          </div>
        </section>

        {/* Main Option Tabs */}
        <section className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <button
            type="button"
            onClick={() => setTab("document")}
            className={`p-5 rounded-2xl border-2 text-left transition-all cursor-pointer ${
              tab === "document"
                ? "border-primary-500 bg-primary-50/60 dark:bg-primary-950/50"
                : "border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-primary-300"
            }`}
          >
            <p className="text-xs font-semibold uppercase tracking-wider text-primary-600 dark:text-primary-400 mb-1">
              Option A
            </p>
            <h2 className="text-lg font-bold text-surface-900 dark:text-white">
              Upload Document
            </h2>
            <p className="text-xs text-surface-500 dark:text-surface-400 mt-1">
              PDF, PPT, PPTX, DOCX, TXT, JPG, PNG · Stored privately on D:\EduMentorAI
            </p>
          </button>

          <button
            type="button"
            onClick={() => setTab("topic")}
            className={`p-5 rounded-2xl border-2 text-left transition-all cursor-pointer ${
              tab === "topic"
                ? "border-primary-500 bg-primary-50/60 dark:bg-primary-950/50"
                : "border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-primary-300"
            }`}
          >
            <p className="text-xs font-semibold uppercase tracking-wider text-accent-600 dark:text-accent-400 mb-1">
              Option B
            </p>
            <h2 className="text-lg font-bold text-surface-900 dark:text-white">
              Learn a Topic
            </h2>
            <p className="text-xs text-surface-500 dark:text-surface-400 mt-1">
              Personalized 12-section lesson adapted to your class, board &amp; language
            </p>
          </button>
        </section>

        {/* Shared Controls: Learning Mode + Language */}
        <section className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {MODE_OPTIONS.map((m) => (
              <button
                key={m.value}
                type="button"
                onClick={() => setMode(m.value)}
                className={`p-3.5 rounded-xl border-2 text-left transition-all cursor-pointer ${
                  mode === m.value
                    ? "border-primary-500 bg-primary-50 dark:bg-primary-950/50"
                    : "border-surface-200 dark:border-surface-800 hover:border-surface-300"
                }`}
              >
                <p className="text-sm font-semibold text-surface-900 dark:text-white">
                  {m.label}
                </p>
                <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
                  {m.desc}
                </p>
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-surface-100 dark:border-surface-800">
            <span className="text-xs font-semibold text-surface-500 dark:text-surface-400">
              Language:
            </span>
            {LANGUAGE_OPTIONS.map((l) => (
              <button
                key={l.value}
                type="button"
                onClick={() => setLanguage(l.value)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors cursor-pointer ${
                  language === l.value
                    ? "bg-primary-600 text-white border-primary-600"
                    : "border-surface-300 dark:border-surface-700 text-surface-600 dark:text-surface-300"
                }`}
              >
                {l.label}
              </button>
            ))}
          </div>

          {mode === "for_exam" && (
            <Input
              id="exam-details"
              label="Exam Details (optional)"
              placeholder="e.g., CBSE Class 10 mid-term, focus on 3-mark and 5-mark questions"
              value={examDetails}
              onChange={(e) => setExamDetails(e.target.value)}
            />
          )}
        </section>

        {/* Option A: Upload Document */}
        {tab === "document" && (
          <section className="space-y-6">
            <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h3 className="font-semibold text-surface-900 dark:text-white">
                  Your Study Documents
                </h3>
                <p className="text-xs text-surface-500 dark:text-surface-400">
                  Local text extraction runs first. Paid OCR 4.1 stays off unless explicitly enabled.
                </p>
              </div>
              <div>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.ppt,.pptx,.docx,.txt,.jpg,.jpeg,.png"
                  onChange={handleFileUpload}
                  className="hidden"
                />
                <Button
                  variant="primary"
                  isLoading={uploading}
                  onClick={() => fileInputRef.current?.click()}
                >
                  {uploading ? "Uploading…" : "Upload Document"}
                </Button>
              </div>
            </div>

            {docsLoading ? (
              <LoadingSpinner size="md" label="Loading documents…" />
            ) : documents.length === 0 ? (
              <EmptyState
                title="No documents uploaded yet"
                message="Upload a PDF, PPTX, DOCX, TXT, or image of your notes to extract chapters and ask grounded questions."
                actionLabel="Upload Document"
                onAction={() => fileInputRef.current?.click()}
              />
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="space-y-3">
                  {documents.map((doc) => {
                    const badge = STATUS_BADGE[doc.status] || STATUS_BADGE.failed;
                    const isSelected = selectedDoc?.id === doc.id;
                    return (
                      <div
                        key={doc.id}
                        className={`p-4 rounded-2xl border-2 transition-all bg-white dark:bg-surface-900 ${
                          isSelected
                            ? "border-primary-500"
                            : "border-surface-200 dark:border-surface-800"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <button
                            type="button"
                            onClick={() => handleSelectDocument(doc)}
                            className="text-left min-w-0 flex-1 cursor-pointer"
                          >
                            <p className="font-semibold text-sm text-surface-900 dark:text-white truncate">
                              {doc.title}
                            </p>
                            <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
                              {doc.page_count} page(s) · {doc.chunk_count} chunk(s) ·{" "}
                              {doc.embedded_chunk_count} embedded
                            </p>
                          </button>
                          <span className={`px-2.5 py-1 rounded-full text-[11px] font-semibold flex-shrink-0 ${badge.cls}`}>
                            {badge.label}
                          </span>
                        </div>

                        {doc.error_message && (
                          <p className="mt-2 text-xs text-warning-700 dark:text-warning-300 bg-warning-50 dark:bg-warning-950/50 rounded-lg p-2">
                            {doc.error_message}
                          </p>
                        )}

                        <div className="mt-3 flex flex-wrap gap-2">
                          <Button size="sm" variant="outline" onClick={() => handleSelectDocument(doc)}>
                            Inspect
                          </Button>
                          {(doc.status === "failed" || doc.status === "ocr_required") && (
                            <Button size="sm" variant="ghost" onClick={() => handleRetry(doc)}>
                              Retry
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="ghost"
                            className="text-danger-600"
                            onClick={() => handleDelete(doc)}
                          >
                            Delete
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Selected Document Structure & RAG Q&A */}
                <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 space-y-5">
                  {!selectedDoc ? (
                    <p className="text-sm text-surface-500 dark:text-surface-400">
                      Select a document to inspect extracted chapters/topics and ask questions.
                    </p>
                  ) : (
                    <>
                      <div>
                        <h4 className="font-bold text-surface-900 dark:text-white">
                          {selectedDoc.title}
                        </h4>
                        <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
                          Extracted Structure ({sections.length} items)
                        </p>
                        {sections.length > 0 ? (
                          <ul className="mt-3 max-h-48 overflow-y-auto space-y-1.5 pr-1">
                            {sections.map((sec) => (
                              <li
                                key={sec.id}
                                className="flex items-center justify-between gap-2 text-xs p-2 rounded-lg bg-surface-50 dark:bg-surface-950"
                              >
                                <button
                                  type="button"
                                  onClick={() => handleGenerateLesson(sec.title, selectedDoc.id)}
                                  className="text-left font-medium text-surface-800 dark:text-surface-200 hover:text-primary-600 truncate cursor-pointer"
                                >
                                  {sec.title}
                                </button>
                                <span className="text-surface-400 whitespace-nowrap">
                                  p.{sec.start_page}
                                  {sec.uncertain ? " · uncertain" : ""}
                                </span>
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <p className="text-xs text-surface-400 mt-2">
                            No headings detected yet.
                          </p>
                        )}
                      </div>

                      <div className="pt-4 border-t border-surface-200 dark:border-surface-800 space-y-3">
                        <h5 className="text-sm font-semibold text-surface-900 dark:text-white">
                          Ask About This Document
                        </h5>
                        <div className="flex flex-wrap gap-2">
                          {SOURCE_OPTIONS.map((opt) => (
                            <button
                              key={opt.value}
                              type="button"
                              onClick={() => setAnswerSource(opt.value)}
                              className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border cursor-pointer ${
                                answerSource === opt.value
                                  ? "bg-accent-600 text-white border-accent-600"
                                  : "border-surface-300 dark:border-surface-700 text-surface-600 dark:text-surface-300"
                              }`}
                            >
                              {opt.label}
                            </button>
                          ))}
                        </div>
                        <textarea
                          rows={3}
                          value={question}
                          onChange={(e) => setQuestion(e.target.value)}
                          placeholder="Ask a question grounded in your uploaded material…"
                          className="w-full px-3.5 py-2.5 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm text-surface-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500 resize-none"
                        />
                        <Button
                          variant="primary"
                          isLoading={asking}
                          disabled={!question.trim()}
                          onClick={handleAskQuestion}
                        >
                          Ask Question
                        </Button>

                        {qaError && (
                          <div className="p-3 rounded-xl bg-danger-50 dark:bg-danger-950/50 text-xs text-danger-600 dark:text-danger-400">
                            {qaError}
                          </div>
                        )}

                        {qaAnswer && (
                          <div className="p-4 rounded-xl bg-surface-50 dark:bg-surface-950 border border-surface-200 dark:border-surface-800 space-y-3">
                            <div className="flex items-center justify-between">
                              <span className="text-xs font-semibold text-surface-700 dark:text-surface-200">
                                Answer
                              </span>
                              <span className="text-[11px] text-surface-500">
                                {qaGrounded ? "Document-grounded" : "Not document-grounded"}
                              </span>
                            </div>
                            <p className="text-sm text-surface-800 dark:text-surface-200 whitespace-pre-wrap">
                              {qaAnswer}
                            </p>
                            {qaSources.length > 0 && (
                              <div className="pt-2 border-t border-surface-200 dark:border-surface-800 space-y-1.5">
                                <p className="text-[11px] font-semibold text-surface-500">
                                  Sources
                                </p>
                                {qaSources.map((s) => (
                                  <div
                                    key={`${s.document_id}-${s.source_number}`}
                                    className="text-[11px] text-surface-600 dark:text-surface-400 bg-white dark:bg-surface-900 p-2 rounded-lg"
                                  >
                                    <strong>[Source {s.source_number}]</strong> {s.document_title} ·
                                    Page {s.page_number}
                                    <p className="mt-0.5 italic">&ldquo;{s.excerpt}&rdquo;</p>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </>
                  )}
                </div>
              </div>
            )}
          </section>
        )}

        {/* Option B: Learn a Topic */}
        {tab === "topic" && (
          <section className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 space-y-4">
            <Input
              id="teaching-topic"
              label="What topic do you want to learn?"
              placeholder="e.g., Photosynthesis, Neural Networks, Probability…"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              {EXAMPLE_TOPICS.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => setTopic(ex)}
                  className="px-3 py-1 rounded-full text-xs border border-surface-200 dark:border-surface-700 text-surface-600 dark:text-surface-300 hover:border-primary-400 cursor-pointer"
                >
                  {ex}
                </button>
              ))}
            </div>
            <Button
              variant="primary"
              size="lg"
              isLoading={generating}
              onClick={() => handleGenerateLesson()}
            >
              Generate Personalized Lesson
            </Button>
          </section>
        )}

        {/* Errors */}
        {lessonError && (
          <div className="p-4 rounded-xl bg-danger-50 dark:bg-danger-950/60 border border-danger-200 dark:border-danger-600/40 text-sm text-danger-600 dark:text-danger-400">
            {lessonError}
          </div>
        )}

        {/* Structured 12-Section Lesson Output */}
        {activeLesson && (
          <section className="rounded-3xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 md:p-8 space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-surface-200 dark:border-surface-800 pb-4">
              <div>
                <p className="text-xs font-semibold text-primary-600 dark:text-primary-400 uppercase tracking-wider">
                  Structured Lesson · {lessonProviders.join(" + ")}
                </p>
                <h2 className="text-2xl font-bold text-surface-900 dark:text-white mt-1">
                  {activeLesson.lesson_title}
                </h2>
              </div>
              {activeLessonId && (
                <Button
                  variant={lessonCompleted ? "secondary" : "primary"}
                  size="sm"
                  disabled={lessonCompleted}
                  onClick={handleCompleteLesson}
                >
                  {lessonCompleted ? "Completed" : "Mark Complete"}
                </Button>
              )}
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="p-4 rounded-xl bg-primary-50/70 dark:bg-primary-950/40">
                <h3 className="text-sm font-semibold mb-2">Learning Objectives</h3>
                <ul className="list-disc pl-5 text-sm space-y-1">
                  {activeLesson.learning_objectives.map((o, i) => (
                    <li key={i}>{o}</li>
                  ))}
                </ul>
              </div>
              <div className="p-4 rounded-xl bg-surface-50 dark:bg-surface-950">
                <h3 className="text-sm font-semibold mb-2">Prerequisites</h3>
                <ul className="list-disc pl-5 text-sm space-y-1">
                  {activeLesson.prerequisite_knowledge.length > 0 ? (
                    activeLesson.prerequisite_knowledge.map((p, i) => <li key={i}>{p}</li>)
                  ) : (
                    <li>None required</li>
                  )}
                </ul>
              </div>
            </div>

            <div>
              <h3 className="text-base font-semibold mb-2">Introduction</h3>
              <p className="text-sm text-surface-700 dark:text-surface-300 leading-relaxed">
                {activeLesson.introduction}
              </p>
            </div>

            <div>
              <h3 className="text-base font-semibold mb-3">Main Concepts</h3>
              <div className="space-y-3">
                {activeLesson.main_concepts.map((c, i) => (
                  <div key={i} className="p-4 rounded-xl border border-surface-200 dark:border-surface-800">
                    <h4 className="font-semibold text-sm">{c.title}</h4>
                    <p className="text-sm text-surface-600 dark:text-surface-400 mt-1">{c.explanation}</p>
                  </div>
                ))}
              </div>
            </div>

            {activeLesson.step_by_step_explanations.length > 0 && (
              <div>
                <h3 className="text-base font-semibold mb-3">Step-by-Step Explanations</h3>
                <ol className="space-y-2">
                  {activeLesson.step_by_step_explanations.map((s) => (
                    <li key={s.step_number} className="p-3 rounded-xl bg-surface-50 dark:bg-surface-950 text-sm">
                      <strong>
                        Step {s.step_number}: {s.heading}
                      </strong>{" "}
                      — {s.detail}
                    </li>
                  ))}
                </ol>
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="p-4 rounded-xl bg-accent-50/70 dark:bg-accent-950/30">
                <h3 className="text-sm font-semibold mb-2">Examples</h3>
                <ul className="list-disc pl-4 text-xs space-y-1">
                  {activeLesson.examples.map((e, i) => (
                    <li key={i}>{e}</li>
                  ))}
                </ul>
              </div>
              <div className="p-4 rounded-xl bg-primary-50/60 dark:bg-primary-950/30">
                <h3 className="text-sm font-semibold mb-2">Real-World Applications</h3>
                <ul className="list-disc pl-4 text-xs space-y-1">
                  {activeLesson.real_world_applications.map((a, i) => (
                    <li key={i}>{a}</li>
                  ))}
                </ul>
              </div>
              <div className="p-4 rounded-xl bg-warning-50/80 dark:bg-warning-950/30">
                <h3 className="text-sm font-semibold mb-2">Common Mistakes</h3>
                <ul className="list-disc pl-4 text-xs space-y-1">
                  {activeLesson.common_mistakes.map((m, i) => (
                    <li key={i}>{m}</li>
                  ))}
                </ul>
              </div>
            </div>

            {activeLesson.knowledge_check_questions.length > 0 && (
              <div>
                <h3 className="text-base font-semibold mb-3">Knowledge Check</h3>
                <div className="space-y-3">
                  {activeLesson.knowledge_check_questions.map((q, i) => (
                    <div key={i} className="p-4 rounded-xl border border-surface-200 dark:border-surface-800 text-sm">
                      <p className="font-medium">{q.question}</p>
                      {q.options.length > 0 && (
                        <ul className="list-disc pl-5 mt-1 text-xs text-surface-600 dark:text-surface-400">
                          {q.options.map((opt, j) => (
                            <li key={j}>{opt}</li>
                          ))}
                        </ul>
                      )}
                      {q.answer_hint && (
                        <p className="mt-2 text-xs text-accent-700 dark:text-accent-300">
                          Hint: {q.answer_hint}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="p-4 rounded-xl bg-surface-100 dark:bg-surface-950 space-y-2">
              <h3 className="text-sm font-semibold">Summary</h3>
              <ul className="list-disc pl-5 text-sm space-y-1">
                {activeLesson.summary.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
              <p className="text-xs text-primary-700 dark:text-primary-300 pt-2">
                <strong>Suggested Next Topic:</strong> {activeLesson.suggested_next_topic}
              </p>
            </div>

            {lessonSources.length > 0 && (
              <div className="space-y-1.5">
                <h3 className="text-sm font-semibold">Source References</h3>
                {lessonSources.map((s) => (
                  <div
                    key={`${s.document_id}-${s.source_number}`}
                    className="text-xs p-2.5 rounded-lg bg-surface-50 dark:bg-surface-950"
                  >
                    <strong>[Source {s.source_number}]</strong> {s.document_title} · Page {s.page_number}
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {/* Phase 3: Explicit User-Triggered AI Teacher Audio/Video Studio */}
        {activeLessonId && (
          <>
            <MediaTeacherPanel lessonId={activeLessonId} language={language} />
            <InteractiveCheckpoints lessonId={activeLessonId} language={language} />
          </>
        )}
      </div>
    </>
  );
}
