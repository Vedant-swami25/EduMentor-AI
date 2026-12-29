"use client";

/* ============================================
   EduMentorAI — Centralized Textbook Library
   Supports CBSE, ICSE, and extensible State Boards with
   board/state/class/subject/medium/year filtering and
   copyright-safe official access.
   ============================================ */

import { useEffect, useState } from "react";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import TextbookReaderModal from "@/components/learn/TextbookReaderModal";
import {
  getTextbookDetail,
  listTextbooks,
  listTextbookSources,
  type TextbookDetail,
  type TextbookSource,
  type TextbookSummary,
} from "@/lib/api/textbooks";

interface Props {
  defaultBoard?: string | null;
  defaultState?: string | null;
  defaultClass?: number | null;
  initialQuery?: string;
}

const BOARD_LABELS: Record<string, string> = {
  CBSE: "CBSE",
  ICSE: "ICSE",
  STATE_BOARD: "State Board",
};

function accessActionLabel(book: TextbookSummary): string {
  if (book.access_type === "authorized_pdf" || book.access_type === "authorized_embedded_reader") {
    return "Read Textbook";
  }
  if (book.access_type === "publisher_purchase_link") {
    return "View Publisher Info";
  }
  if (book.access_type === "metadata_only") {
    return "View Syllabus Info";
  }
  return "Open Official Textbook";
}

export default function TextbookLibrary({
  defaultBoard,
  defaultState,
  defaultClass,
  initialQuery = "",
}: Props) {
  const [board, setBoard] = useState(
    defaultBoard && defaultBoard !== "OTHER" ? defaultBoard : ""
  );
  const [stateCode, setStateCode] = useState(defaultState || "");
  const [classLevel, setClassLevel] = useState<string>(
    defaultClass ? String(defaultClass) : ""
  );
  const [subject, setSubject] = useState("");
  const [medium, setMedium] = useState("");
  const [year, setYear] = useState("");
  const [query, setQuery] = useState(initialQuery);

  const [books, setBooks] = useState<TextbookSummary[]>([]);
  const [sources, setSources] = useState<TextbookSource[]>([]);
  const [mediums, setMediums] = useState<string[]>([]);
  const [years, setYears] = useState<string[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activeBook, setActiveBook] = useState<TextbookDetail | null>(null);
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      listTextbooks({
        board: board || undefined,
        state: board === "STATE_BOARD" && stateCode ? stateCode : undefined,
        class_level: classLevel ? Number(classLevel) : undefined,
        subject: subject || undefined,
        medium: medium || undefined,
        syllabus_year: year || undefined,
        q: query.trim() || undefined,
        page_size: 48,
      }),
      listTextbookSources({
        board: board || undefined,
      }),
    ])
      .then(([bookRes, srcRes]) => {
        if (cancelled) return;
        setBooks(bookRes.items);
        setTotal(bookRes.total);
        setMediums(bookRes.available_mediums);
        setYears(bookRes.available_years);
        setSources(srcRes);
        setError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Could not load textbooks right now.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [board, stateCode, classLevel, subject, medium, year, query, reloadNonce]);

  function loadLibrary() {
    setLoading(true);
    setReloadNonce((n) => n + 1);
  }

  async function handleOpenBook(book: TextbookSummary) {
    setOpeningId(book.id);
    try {
      const detail = await getTextbookDetail(book.id);
      setActiveBook(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open textbook details.");
    } finally {
      setOpeningId(null);
    }
  }

  const stateSources = sources.filter((s) => s.board_code === "STATE_BOARD" && s.state_code);
  const selectedStateSource = stateSources.find((s) => s.state_code === stateCode);

  return (
    <div className="space-y-6">
      {/* Filters */}
      <section className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-xl font-bold text-surface-900 dark:text-white">
              Textbook Library
            </h2>
            <p className="text-xs text-surface-500 dark:text-surface-400">
              Official textbook links and syllabus catalogues with source attribution and copyright notices.
            </p>
          </div>
          <span className="text-xs font-semibold text-surface-500">
            {total} resource(s) found
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search textbook, subject, or source…"
            aria-label="Search textbooks"
            className="px-3.5 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm text-surface-900 dark:text-white placeholder:text-surface-400"
          />

          <select
            value={board}
            onChange={(e) => {
              setBoard(e.target.value);
              if (e.target.value !== "STATE_BOARD") setStateCode("");
            }}
            aria-label="Filter by board"
            className="px-3.5 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm text-surface-900 dark:text-white"
          >
            <option value="">All Boards</option>
            <option value="CBSE">CBSE</option>
            <option value="ICSE">ICSE</option>
            <option value="STATE_BOARD">State Board</option>
          </select>

          <select
            value={classLevel}
            onChange={(e) => setClassLevel(e.target.value)}
            aria-label="Filter by class"
            className="px-3.5 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm text-surface-900 dark:text-white"
          >
            <option value="">All Classes (1–12)</option>
            {Array.from({ length: 12 }, (_, i) => i + 1).map((c) => (
              <option key={c} value={String(c)}>
                Class {c}
              </option>
            ))}
          </select>

          <input
            type="text"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="Subject (e.g., Mathematics, Science)"
            aria-label="Filter by subject"
            className="px-3.5 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm text-surface-900 dark:text-white placeholder:text-surface-400"
          />

          <select
            value={medium}
            onChange={(e) => setMedium(e.target.value)}
            aria-label="Filter by medium"
            className="px-3.5 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm text-surface-900 dark:text-white"
          >
            <option value="">All Mediums</option>
            {mediums.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>

          <select
            value={year}
            onChange={(e) => setYear(e.target.value)}
            aria-label="Filter by academic year"
            className="px-3.5 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm text-surface-900 dark:text-white"
          >
            <option value="">All Academic Years</option>
            {years.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>

        {board === "STATE_BOARD" && (
          <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-surface-100 dark:border-surface-800">
            <select
              value={stateCode}
              onChange={(e) => setStateCode(e.target.value)}
              aria-label="Filter by state"
              className="px-3.5 py-2 rounded-xl border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-950 text-sm text-surface-900 dark:text-white"
            >
              <option value="">All States (Integrated &amp; Registry)</option>
              <option value="MH">Maharashtra — Verified (Balbharati)</option>
              <option value="GJ">Gujarat — Registry Only</option>
              <option value="RJ">Rajasthan — Registry Only</option>
              <option value="UP">Uttar Pradesh — Registry Only</option>
              <option value="MP">Madhya Pradesh — Registry Only</option>
              <option value="KA">Karnataka — Registry Only</option>
              <option value="TN">Tamil Nadu — Registry Only</option>
              <option value="KL">Kerala — Registry Only</option>
              <option value="WB">West Bengal — Registry Only</option>
              <option value="TS">Telangana — Registry Only</option>
              <option value="AP">Andhra Pradesh — Registry Only</option>
              <option value="PB">Punjab — Registry Only</option>
              <option value="HR">Haryana — Registry Only</option>
              <option value="BR">Bihar — Registry Only</option>
              <option value="AS">Assam — Registry Only</option>
              <option value="OD">Odisha — Registry Only</option>
            </select>
            {selectedStateSource?.integration_status === "registry_only" && (
              <span className="text-xs text-warning-700 dark:text-warning-300">
                {selectedStateSource.name}: official portal registered, catalogue not yet integrated.
              </span>
            )}
          </div>
        )}
      </section>

      {error && <ErrorState message={error} onRetry={loadLibrary} />}

      {loading ? (
        <div className="py-12">
          <LoadingSpinner size="md" label="Loading textbook library…" />
        </div>
      ) : books.length === 0 ? (
        <div className="space-y-3">
          <EmptyState
            title="No verified textbooks match these filters"
            message={
              selectedStateSource?.integration_status === "registry_only"
                ? `${selectedStateSource.name} is registered as an official portal, but its textbook catalogue has not yet been integrated and verified.`
                : "Try clearing one or more filters to browse available official textbooks and syllabuses."
            }
          />
          <div className="flex justify-center">
            <button
              type="button"
              onClick={() => {
                setBoard("");
                setStateCode("");
                setClassLevel("");
                setSubject("");
                setMedium("");
                setYear("");
                setQuery("");
              }}
              className="px-4 py-2 rounded-xl text-xs font-semibold bg-primary-600 text-white hover:bg-primary-700 transition-colors cursor-pointer"
            >
              Show All Verified Textbooks
            </button>
          </div>
        </div>
      ) : (
        <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {books.map((book) => {
            const boardLabel =
              book.board_code === "STATE_BOARD"
                ? `State Board${book.state_code ? ` · ${book.state_code}` : ""}`
                : BOARD_LABELS[book.board_code] || book.board_code;

            return (
              <article
                key={book.id}
                className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 flex flex-col justify-between gap-4 hover:border-primary-400 dark:hover:border-primary-600 transition-all"
              >
                <div className="space-y-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="w-11 h-14 rounded-lg gradient-primary text-white flex items-center justify-center font-bold text-sm flex-shrink-0 shadow-sm">
                      {book.class_level}
                    </div>
                    <div className="flex flex-wrap justify-end gap-1.5">
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-primary-50 dark:bg-primary-950 text-primary-700 dark:text-primary-300">
                        {boardLabel}
                      </span>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-surface-100 dark:bg-surface-800 text-surface-600 dark:text-surface-300">
                        {book.medium}
                      </span>
                    </div>
                  </div>

                  <div>
                    <h3 className="font-bold text-surface-900 dark:text-white leading-snug">
                      {book.title}
                    </h3>
                    <p className="text-xs text-surface-500 dark:text-surface-400 mt-1">
                      Class {book.class_level} · {book.subject_name}
                      {book.syllabus_year ? ` · ${book.syllabus_year}` : ""}
                    </p>
                    {book.chapter_count != null && (
                      <p className="text-xs text-accent-700 dark:text-accent-300 mt-0.5">
                        {book.chapter_count} chapter(s) indexed
                      </p>
                    )}
                  </div>

                  <p className="text-[11px] text-surface-500 dark:text-surface-400 line-clamp-2">
                    Source: {book.source_name}
                  </p>
                </div>

                <div className="space-y-2 pt-2 border-t border-surface-100 dark:border-surface-800">
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={openingId === book.id}
                      onClick={() => handleOpenBook(book)}
                      className="flex-1 px-3 py-2 rounded-xl text-xs font-semibold bg-primary-600 text-white hover:bg-primary-700 transition-colors cursor-pointer disabled:opacity-60"
                    >
                      {openingId === book.id ? "Opening…" : accessActionLabel(book)}
                    </button>
                    <a
                      href={book.document_url || book.official_source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="px-3 py-2 rounded-xl text-xs font-semibold border border-surface-300 dark:border-surface-700 text-surface-700 dark:text-surface-200 hover:bg-surface-100 dark:hover:bg-surface-800"
                      aria-label={`Open official source for ${book.title}`}
                    >
                      ↗
                    </a>
                  </div>
                  {book.download_allowed && book.redistribution_allowed && (
                    <p className="text-[10px] text-accent-600 dark:text-accent-400 font-medium">
                      Authorized download available
                    </p>
                  )}
                </div>
              </article>
            );
          })}
        </section>
      )}

      {/* Official Source Registry Status */}
      {sources.length > 0 && (
        <section className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-5 space-y-3">
          <h3 className="text-sm font-bold text-surface-900 dark:text-white">
            Official Source Attribution &amp; Coverage Status
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
            {sources.map((src) => (
              <div
                key={src.code}
                className="p-3 rounded-xl border border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-950 flex items-start justify-between gap-2"
              >
                <div className="min-w-0">
                  <a
                    href={src.catalog_url || src.official_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-semibold text-surface-900 dark:text-white hover:text-primary-600 truncate block"
                  >
                    {src.name} ↗
                  </a>
                  <p className="text-[11px] text-surface-500">
                    {BOARD_LABELS[src.board_code] || src.board_code}
                    {src.state_code ? ` · ${src.state_code}` : ""}
                  </p>
                </div>
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-semibold flex-shrink-0 ${
                    src.integration_status === "verified"
                      ? "bg-accent-100 text-accent-700 dark:bg-accent-950 dark:text-accent-300"
                      : "bg-surface-200 text-surface-600 dark:bg-surface-800 dark:text-surface-400"
                  }`}
                >
                  {src.integration_status === "verified" ? "Verified" : "Registry Only"}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}

      {activeBook && (
        <TextbookReaderModal textbook={activeBook} onClose={() => setActiveBook(null)} />
      )}
    </div>
  );
}
