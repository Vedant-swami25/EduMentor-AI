"use client";

/* ============================================
   EduMentorAI — Teaching Room
   Option A: Upload Document
   Option B: Learn a Topic
   3 Modes: Basic Overview, For Exam, Topic Mastery
   3 Languages: English, Hindi, Hinglish
   ============================================ */

import { Suspense, useState, useEffect, useRef } from "react";
import { useSearchParams } from "next/navigation";
import Header from "@/components/dashboard/Header";
import InteractiveCheckpoints from "@/components/teaching/InteractiveCheckpoints";
import LessonConversationPanel from "@/components/teaching/LessonConversationPanel";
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
  listTeachingDocuments,
  markLessonCompleted,
  retryDocumentProcessing,
  uploadTeachingDocument,
  type AnswerSource,
  type DocumentSection,
  type LanguageCode,
  type LearningMode,
  type SourceCitation,
  type StructuredLesson,
  type TeachingDocument,
} from "@/lib/api/teaching";

const INTERNAL_TERM_RE =
  /nvidia|nemotron|mistral|groq|gemini|llama|orchestrat|api[_\s]?key|ocr\s*4|d:\\|free[_\s]?tier|model\s*id|embedding|pgvector|rag\b|primary\s*brain|404|429|500/i;

const ERROR_CODE_MESSAGES: Record<string, string> = {
  AUTH_ERROR: "Unable to connect to the teaching service due to an authentication issue.",
  INVALID_REQUEST: "Please check your topic details and try again.",
  PROVIDER_ACCESS_DENIED:
    "This teaching service is temporarily unavailable due to access permissions. Please try again later.",
  PROVIDER_UNAVAILABLE: "The teaching service is temporarily unavailable. Please try again shortly.",
  RATE_LIMIT_EXCEEDED: "Too many requests right now. Please wait a moment and try again.",
  PROVIDER_TIMEOUT: "Generating this took longer than expected. Please try again.",
  NOT_CONFIGURED: "This teaching feature is not configured yet. Please check back later.",
  BUDGET_EXCEEDED: "Today's usage limit has been reached. Please try again tomorrow.",
  INVALID_AI_RESPONSE: "We received an unexpected response while preparing your lesson. Please try again.",
  LESSON_VALIDATION_ERROR: "We received an incomplete lesson format. Please try generating again.",
  DATABASE_PERSISTENCE_ERROR: "Your lesson could not be saved right now. Please try again.",
  INSUFFICIENT_DOCUMENT_CONTEXT:
    "The uploaded document does not contain enough relevant content for this topic.",
};

function formatStudentMessage(
  raw: string | null | undefined,
  fallback: string,
  errorCode?: string | null
): string {
  if (errorCode && ERROR_CODE_MESSAGES[errorCode]) {
    return ERROR_CODE_MESSAGES[errorCode];
  }
  if (!raw) return fallback;
  return INTERNAL_TERM_RE.test(raw) ? fallback : raw;
}

type RoomTab = "topic" | "document";

const STATUS_BADGE: Record<TeachingDocument["status"], { label: string; cls: string }> = {
  uploaded: { label: "Uploaded", cls: "bg-surface-200 text-surface-700 dark:bg-surface-800 dark:text-surface-300" },
  queued: { label: "Uploaded", cls: "bg-surface-200 text-surface-700 dark:bg-surface-800 dark:text-surface-300" },
  processing: { label: "Processing", cls: "bg-primary-100 text-primary-700 dark:bg-primary-950 dark:text-primary-300" },
  ocr_required: { label: "Needs Scan Reading", cls: "bg-warning-100 text-warning-700 dark:bg-warning-950 dark:text-warning-300" },
  embedding: { label: "Analyzing", cls: "bg-primary-100 text-primary-700 dark:bg-primary-950 dark:text-primary-300" },
  ready: { label: "Ready to Learn", cls: "bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300" },
  failed: { label: "Processing Failed", cls: "bg-danger-50 text-danger-600 dark:bg-danger-950 dark:text-danger-400" },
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

function TeachingRoomContent() {
  const { addToast } = useToast();
  const searchParams = useSearchParams();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const initialTopicParam = searchParams.get("topic") || "";
  const initialDocParam = searchParams.get("doc") || "";
  const initialModeParam = searchParams.get("mode") as LearningMode | null;
  const validInitialMode: LearningMode =
    initialModeParam === "basic_overview" ||
    initialModeParam === "for_exam" ||
    initialModeParam === "topic_mastery"
      ? initialModeParam
      : "basic_overview";

  const [tab, setTab] = useState<RoomTab>(initialTopicParam ? "topic" : "document");

  // Documents state
  const [documents, setDocuments] = useState<TeachingDocument[]>([]);
  const [docsLoading, setDocsLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [selectedDoc, setSelectedDoc] = useState<TeachingDocument | null>(null);
  const [sections, setSections] = useState<DocumentSection[]>([]);

  // Topic & Lesson state
  const [topic, setTopic] = useState(initialTopicParam);
  const [mode, setMode] = useState<LearningMode>(validInitialMode);
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [answerSource, setAnswerSource] = useState<AnswerSource>("document_only");
  const [examDetails, setExamDetails] = useState("");
  const [generating, setGenerating] = useState(false);
  const [lessonError, setLessonError] = useState<string | null>(null);
  const [activeLessonId, setActiveLessonId] = useState<string | null>(null);
  const [activeLesson, setActiveLesson] = useState<StructuredLesson | null>(null);
  const [lessonSources, setLessonSources] = useState<SourceCitation[]>([]);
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
    listTeachingDocuments()
      .then((res) => {
        if (cancelled) return;
        setDocuments(res.documents);
        if (initialDocParam) {
          const match = res.documents.find((d) => d.id === initialDocParam);
          if (match) {
            setSelectedDoc(match);
            setTab("document");
            getDocumentStructure(match.id)
              .then((secs) => {
                if (!cancelled) setSections(secs);
              })
              .catch(() => {});
          }
        }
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
  }, [initialDocParam]);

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
      addToast("success", "Document deleted from your study library.");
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
        if (res.error_code) {
          console.warn("Lesson generation failed with category:", res.error_code);
        }
        setLessonError(
          formatStudentMessage(
            res.error,
            "We couldn't generate this lesson right now. Please try again shortly.",
            res.error_code
          )
        );
        return;
      }
      setActiveLessonId(res.data.lesson_id || null);
      setActiveLesson(res.data.lesson);
      setLessonSources(res.data.sources || []);
    } catch (err) {
      setLessonError(
        formatStudentMessage(
          err instanceof Error ? err.message : null,
          "We couldn't generate this lesson right now. Please try again shortly."
        )
      );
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
        if (res.error_code) {
          console.warn("Question answering failed with category:", res.error_code);
        }
        setQaError(
          formatStudentMessage(
            res.error,
            "We couldn't answer that question right now. Please try again shortly.",
            res.error_code
          )
        );
        return;
      }
      setQaAnswer(res.data.answer || "");
      setQaSources(res.data.sources || []);
      setQaGrounded(res.grounded);
    } catch (err) {
      setQaError(
        formatStudentMessage(
          err instanceof Error ? err.message : null,
          "We couldn't answer that question right now. Please try again shortly."
        )
      );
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
              PDF, PPT, PPTX, DOCX, TXT, JPG, PNG · Stored privately in your account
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
                  Works best with text-based notes, textbooks, and clear slides. Scanned images are flagged automatically if extra reading is needed.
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
                              {doc.page_count} page(s) · {doc.chunk_count} section(s)
                            </p>
                          </button>
                          <span className={`px-2.5 py-1 rounded-full text-[11px] font-semibold flex-shrink-0 ${badge.cls}`}>
                            {badge.label}
                          </span>
                        </div>

                        {doc.error_message && (
                          <p className="mt-2 text-xs text-warning-700 dark:text-warning-300 bg-warning-50 dark:bg-warning-950/50 rounded-lg p-2">
                            {formatStudentMessage(
                              doc.error_message,
                              "This document needs additional processing before it can be studied."
                            )}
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

                {/* Selected Document Structure & Q&A */}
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
                        <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
                          <span className="px-2 py-0.5 rounded-full bg-surface-100 dark:bg-surface-800 text-surface-700 dark:text-surface-300">
                            {selectedDoc.page_count} page(s)
                          </span>
                          <span className="px-2 py-0.5 rounded-full bg-primary-50 dark:bg-primary-950 text-primary-700 dark:text-primary-300">
                            {(selectedDoc.structure_json?.chapters?.length || 0)} chapter(s)
                          </span>
                          {(selectedDoc.structure_json?.definitions_count || 0) > 0 && (
                            <span className="px-2 py-0.5 rounded-full bg-accent-50 dark:bg-accent-950 text-accent-700 dark:text-accent-300">
                              {selectedDoc.structure_json.definitions_count} definition(s)
                            </span>
                          )}
                          {(selectedDoc.structure_json?.formulas_count || 0) > 0 && (
                            <span className="px-2 py-0.5 rounded-full bg-accent-50 dark:bg-accent-950 text-accent-700 dark:text-accent-300">
                              {selectedDoc.structure_json.formulas_count} formula(s)
                            </span>
                          )}
                          {(selectedDoc.structure_json?.examples_count || 0) > 0 && (
                            <span className="px-2 py-0.5 rounded-full bg-surface-100 dark:bg-surface-800 text-surface-700 dark:text-surface-300">
                              {selectedDoc.structure_json.examples_count} example(s)
                            </span>
                          )}
                          {(selectedDoc.structure_json?.tables_count || 0) > 0 && (
                            <span className="px-2 py-0.5 rounded-full bg-surface-100 dark:bg-surface-800 text-surface-700 dark:text-surface-300">
                              {selectedDoc.structure_json.tables_count} table(s)
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-surface-500 dark:text-surface-400 mt-3">
                          Document Outline ({sections.length} detected items)
                        </p>
                        {sections.length > 0 ? (
                          <ul className="mt-2 max-h-56 overflow-y-auto space-y-1.5 pr-1">
                            {sections.map((sec) => (
                              <li
                                key={sec.id}
                                className="flex items-center justify-between gap-2 text-xs p-2 rounded-lg bg-surface-50 dark:bg-surface-950"
                              >
                                <div className="min-w-0 flex-1">
                                  <span className="text-[10px] uppercase tracking-wider text-surface-400 mr-1.5">
                                    {sec.section_type}
                                  </span>
                                  <span className="font-medium text-surface-800 dark:text-surface-200">
                                    {sec.title}
                                  </span>
                                  <span className="ml-1.5 text-[10px] text-surface-400">
                                    p.{sec.start_page}
                                  </span>
                                </div>
                                <button
                                  type="button"
                                  onClick={() => handleGenerateLesson(sec.title, selectedDoc.id)}
                                  className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-primary-600 text-white hover:bg-primary-700 whitespace-nowrap cursor-pointer"
                                >
                                  Learn This Topic
                                </button>
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <p className="text-xs text-surface-400 mt-2">
                            No headings detected automatically. Enter a topic below to learn from this document.
                          </p>
                        )}
                        <div className="mt-3 pt-3 border-t border-surface-100 dark:border-surface-800 flex flex-col sm:flex-row gap-2">
                          <input
                            type="text"
                            value={topic}
                            onChange={(e) => setTopic(e.target.value)}
                            placeholder="Or enter a topic from this document…"
                            aria-label="Manual topic from document"
                            className="flex-1 px-3 py-1.5 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-xs text-surface-900 dark:text-white placeholder:text-surface-400"
                          />
                          <Button
                            size="sm"
                            variant="outline"
                            isLoading={generating}
                            disabled={!topic.trim()}
                            onClick={() => handleGenerateLesson(topic, selectedDoc.id)}
                          >
                            Teach Topic
                          </Button>
                        </div>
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
                  Personalized Lesson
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

            {activeLesson.simple_explanation && (
              <div className="p-4 rounded-xl bg-accent-50/70 dark:bg-accent-950/30 border border-accent-200/70 dark:border-accent-800/60">
                <h3 className="text-sm font-semibold mb-1.5">Simple Explanation</h3>
                <p className="text-sm text-surface-800 dark:text-surface-200 leading-relaxed">
                  {activeLesson.simple_explanation}
                </p>
              </div>
            )}

            {activeLesson.detailed_explanation && (
              <div>
                <h3 className="text-base font-semibold mb-2">Detailed Explanation</h3>
                <p className="text-sm text-surface-700 dark:text-surface-300 leading-relaxed whitespace-pre-wrap">
                  {activeLesson.detailed_explanation}
                </p>
              </div>
            )}

            {((activeLesson.definitions && activeLesson.definitions.length > 0) ||
              (activeLesson.formulas && activeLesson.formulas.length > 0)) && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {activeLesson.definitions && activeLesson.definitions.length > 0 && (
                  <div className="p-4 rounded-xl border border-surface-200 dark:border-surface-800">
                    <h3 className="text-sm font-semibold mb-2">Important Definitions</h3>
                    <ul className="list-disc pl-5 text-xs space-y-1.5">
                      {activeLesson.definitions.map((d, i) => (
                        <li key={i}>{d}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {activeLesson.formulas && activeLesson.formulas.length > 0 && (
                  <div className="p-4 rounded-xl border border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-950">
                    <h3 className="text-sm font-semibold mb-2">Key Formulas</h3>
                    <ul className="space-y-1.5 text-xs font-mono">
                      {activeLesson.formulas.map((f, i) => (
                        <li key={i}>{f}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}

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

            {activeLesson.important_points && activeLesson.important_points.length > 0 && (
              <div className="p-4 rounded-xl bg-primary-50/50 dark:bg-primary-950/30">
                <h3 className="text-sm font-semibold mb-2">Important Points to Remember</h3>
                <ul className="list-disc pl-5 text-xs space-y-1">
                  {activeLesson.important_points.map((pt, i) => (
                    <li key={i}>{pt}</li>
                  ))}
                </ul>
              </div>
            )}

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

        {/* Follow-Up Teaching Chat, Guided Audio/Video Studio & Checkpoints */}
        {activeLessonId && (
          <>
            <LessonConversationPanel
              lessonId={activeLessonId}
              language={language}
              answerSource={answerSource}
              hasDocument={Boolean(selectedDoc)}
              formatError={formatStudentMessage}
            />
            <MediaTeacherPanel lessonId={activeLessonId} language={language} />
            <InteractiveCheckpoints lessonId={activeLessonId} language={language} />
          </>
        )}
      </div>
    </>
  );
}

export default function TeachingRoomPage() {
  return (
    <Suspense
      fallback={
        <>
          <Header title="Teaching Room" />
          <div className="py-12">
            <LoadingSpinner size="lg" label="Loading Teaching Room…" />
          </div>
        </>
      }
    >
      <TeachingRoomContent />
    </Suspense>
  );
}
