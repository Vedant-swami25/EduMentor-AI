"use client";

/* ============================================
   EduMentorAI — Textbook Reader & Chapter Drawer
   Supports authorized PDF/embedded reading (zoom, fullscreen,
   chapter sidebar, download only when permitted) and honest
   external-source access when framing/redistribution is restricted.
   ============================================ */

import { useState } from "react";
import Link from "next/link";
import type { TextbookDetail, TextbookChapter } from "@/lib/api/textbooks";
import type { LearningMode } from "@/lib/api/teaching";

interface Props {
  textbook: TextbookDetail;
  onClose: () => void;
}

const MODE_LINKS: { mode: LearningMode; label: string }[] = [
  { mode: "basic_overview", label: "Basic Overview" },
  { mode: "for_exam", label: "For Exam" },
  { mode: "topic_mastery", label: "Topic Mastery" },
];

export default function TextbookReaderModal({ textbook, onClose }: Props) {
  const [zoom, setZoom] = useState(100);
  const [fullscreen, setFullscreen] = useState(false);
  const [chapterQuery, setChapterQuery] = useState("");
  const [selectedChapter, setSelectedChapter] = useState<TextbookChapter | null>(
    textbook.chapters[0] || null
  );

  const canEmbed =
    textbook.embedding_allowed &&
    (textbook.access_type === "authorized_pdf" ||
      textbook.access_type === "authorized_embedded_reader") &&
    Boolean(textbook.document_url);

  const canDownload = textbook.download_allowed && textbook.redistribution_allowed && Boolean(textbook.document_url);

  const filteredChapters = textbook.chapters.filter((ch) => {
    if (!chapterQuery.trim()) return true;
    const term = chapterQuery.toLowerCase();
    return (
      ch.title.toLowerCase().includes(term) ||
      ch.topics_json.some((t) => t.toLowerCase().includes(term))
    );
  });

  const externalUrl = textbook.document_url || textbook.official_source_url;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-2 sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label={textbook.title}
    >
      <div
        className={`flex flex-col bg-white dark:bg-surface-900 border border-surface-200 dark:border-surface-800 shadow-2xl overflow-hidden ${
          fullscreen ? "w-full h-full rounded-none" : "w-full max-w-6xl max-h-[92vh] rounded-3xl"
        }`}
      >
        {/* Top bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 border-b border-surface-200 dark:border-surface-800">
          <div className="min-w-0">
            <p className="text-xs font-semibold text-primary-600 dark:text-primary-400">
              {textbook.board_code === "STATE_BOARD"
                ? `State Board${textbook.state_code ? ` (${textbook.state_code})` : ""}`
                : textbook.board_code}{" "}
              · Class {textbook.class_level} · {textbook.medium}
            </p>
            <h2 className="text-lg font-bold text-surface-900 dark:text-white truncate">
              {textbook.title}
            </h2>
          </div>

          <div className="flex items-center gap-2">
            {canEmbed && (
              <>
                <button
                  type="button"
                  onClick={() => setZoom((z) => Math.max(70, z - 15))}
                  className="px-2.5 py-1.5 rounded-lg text-xs font-semibold border border-surface-300 dark:border-surface-700 cursor-pointer"
                  aria-label="Zoom out"
                >
                  −
                </button>
                <span className="text-xs font-medium w-10 text-center">{zoom}%</span>
                <button
                  type="button"
                  onClick={() => setZoom((z) => Math.min(180, z + 15))}
                  className="px-2.5 py-1.5 rounded-lg text-xs font-semibold border border-surface-300 dark:border-surface-700 cursor-pointer"
                  aria-label="Zoom in"
                >
                  +
                </button>
              </>
            )}
            <button
              type="button"
              onClick={() => setFullscreen((f) => !f)}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-surface-300 dark:border-surface-700 cursor-pointer"
            >
              {fullscreen ? "Exit Fullscreen" : "Fullscreen"}
            </button>
            {canDownload && (
              <a
                href={textbook.document_url || "#"}
                target="_blank"
                rel="noopener noreferrer"
                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-accent-600 text-white hover:bg-accent-700"
              >
                Download PDF
              </a>
            )}
            <button
              type="button"
              onClick={onClose}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-surface-100 dark:bg-surface-800 hover:bg-surface-200 dark:hover:bg-surface-700 cursor-pointer"
              aria-label="Close textbook reader"
            >
              Close
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="flex-1 min-h-0 flex flex-col lg:flex-row overflow-y-auto lg:overflow-hidden">
          {/* Chapter Sidebar */}
          <aside className="w-full lg:w-80 border-b lg:border-b-0 lg:border-r border-surface-200 dark:border-surface-800 p-4 flex flex-col gap-3 lg:overflow-y-auto bg-surface-50 dark:bg-surface-950/60">
            <div>
              <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                Chapters {textbook.chapters.length > 0 ? `(${textbook.chapters.length})` : ""}
              </h3>
              {textbook.chapters.length > 0 && (
                <input
                  type="search"
                  value={chapterQuery}
                  onChange={(e) => setChapterQuery(e.target.value)}
                  placeholder="Search chapters or topics…"
                  className="mt-2 w-full px-3 py-1.5 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-900 text-xs"
                />
              )}
            </div>

            {filteredChapters.length === 0 ? (
              <p className="text-xs text-surface-500 dark:text-surface-400 leading-relaxed">
                Chapter index is not yet populated for this title. Open the official source to view
                all chapters, or enter any chapter title in Teaching Room to start studying.
              </p>
            ) : (
              <ul className="space-y-1.5">
                {filteredChapters.map((ch) => (
                  <li key={ch.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedChapter(ch)}
                      className={`w-full text-left p-2.5 rounded-xl border text-xs transition-colors cursor-pointer ${
                        selectedChapter?.id === ch.id
                          ? "border-primary-500 bg-primary-50 dark:bg-primary-950/60 font-semibold"
                          : "border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-primary-300"
                      }`}
                    >
                      <span className="text-primary-600 dark:text-primary-400 mr-1.5">
                        Ch {ch.chapter_number}.
                      </span>
                      <span>{ch.title}</span>
                      {ch.is_sample && (
                        <span className="ml-1.5 text-[10px] text-surface-400">(Overview)</span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            )}

            <div className="mt-auto pt-3 border-t border-surface-200 dark:border-surface-800 space-y-2 text-[11px] text-surface-500 dark:text-surface-400">
              <p>
                <strong>Source:</strong> {textbook.source_name}
              </p>
              <p>{textbook.copyright_status}</p>
            </div>
          </aside>

          {/* Main View */}
          <div className="flex-1 p-5 overflow-y-auto space-y-5">
            {canEmbed ? (
              <div className="w-full h-[55vh] rounded-2xl border border-surface-200 dark:border-surface-800 overflow-auto bg-surface-100 dark:bg-surface-950">
                <iframe
                  title={textbook.title}
                  src={textbook.document_url || ""}
                  style={{
                    width: `${zoom}%`,
                    height: `${zoom}%`,
                    minWidth: "100%",
                    minHeight: "100%",
                  }}
                  className="border-0"
                  sandbox="allow-scripts allow-same-origin allow-popups"
                />
              </div>
            ) : (
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-950 p-6 space-y-3">
                <p className="text-sm font-semibold text-surface-900 dark:text-white">
                  {textbook.access_type === "publisher_purchase_link"
                    ? "Publisher Edition Information"
                    : "Official External Textbook Access"}
                </p>
                <p className="text-xs text-surface-600 dark:text-surface-400 leading-relaxed">
                  {textbook.access_type === "publisher_purchase_link"
                    ? "This prescribed title is published by private publishers. EduMentorAI does not host or redistribute copyrighted publisher PDFs."
                    : "To respect publisher copyright and portal framing restrictions, this textbook opens directly on its official government/board website rather than being embedded or rehosted here."}
                </p>
                <div className="flex flex-wrap gap-3 pt-1">
                  <a
                    href={externalUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold bg-primary-600 text-white hover:bg-primary-700 transition-colors"
                  >
                    {textbook.access_type === "publisher_purchase_link"
                      ? "View Official Board List"
                      : "Open Official Source"}
                    <span aria-hidden="true">↗</span>
                  </a>
                </div>
              </div>
            )}

            {/* Selected Chapter Learning Launcher */}
            {selectedChapter ? (
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 p-5 space-y-3">
                <div>
                  <p className="text-xs font-semibold text-accent-600 dark:text-accent-400 uppercase tracking-wider">
                    Chapter {selectedChapter.chapter_number}
                  </p>
                  <h4 className="text-lg font-bold text-surface-900 dark:text-white">
                    {selectedChapter.title}
                  </h4>
                  {selectedChapter.description && (
                    <p className="text-sm text-surface-600 dark:text-surface-400 mt-1">
                      {selectedChapter.description}
                    </p>
                  )}
                </div>
                {selectedChapter.topics_json.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {selectedChapter.topics_json.map((topic) => (
                      <span
                        key={topic}
                        className="px-2.5 py-1 rounded-full text-xs bg-surface-100 dark:bg-surface-800 text-surface-700 dark:text-surface-300"
                      >
                        {topic}
                      </span>
                    ))}
                  </div>
                )}
                <div className="pt-2 space-y-2">
                  <p className="text-xs font-semibold text-surface-500">
                    Start learning this chapter in Teaching Room:
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {MODE_LINKS.map((m) => (
                      <Link
                        key={m.mode}
                        href={`/teaching-room?topic=${encodeURIComponent(
                          `${selectedChapter.title} (${textbook.subject_name}, Class ${textbook.class_level})`
                        )}&mode=${m.mode}`}
                        className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-primary-600 text-white hover:bg-primary-700 transition-colors"
                      >
                        {m.label} →
                      </Link>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <div className="rounded-2xl border border-surface-200 dark:border-surface-800 p-5 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h4 className="text-sm font-bold text-surface-900 dark:text-white">
                    Study {textbook.subject_name} in Teaching Room
                  </h4>
                  <p className="text-xs text-surface-500 dark:text-surface-400">
                    Choose Basic Overview, For Exam, or Topic Mastery for any chapter from this book.
                  </p>
                </div>
                <Link
                  href={`/teaching-room?topic=${encodeURIComponent(
                    `${textbook.subject_name} Class ${textbook.class_level}`
                  )}&mode=basic_overview`}
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-primary-600 text-white hover:bg-primary-700"
                >
                  Start Learning →
                </Link>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
