"use client";

/* ============================================
   EduMentorAI — Learn Section (Phase 1 Functional)
   Hierarchy: Board -> Class -> Subject -> Chapter -> Topic -> Concept
   Uses student profile defaults + centralized curriculum API.
   ============================================ */

import { Suspense, useState, useEffect, useCallback } from "react";
import { useSearchParams } from "next/navigation";
import Header from "@/components/dashboard/Header";
import TextbookLibrary from "@/components/learn/TextbookLibrary";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import * as curriculumApi from "@/lib/api/curriculum";
import { getStudentProfile } from "@/lib/api/learner";
import type {
  Board,
  Chapter,
  Concept,
  CurriculumBoard,
  CurriculumSubject,
  StateBoard,
  Topic,
} from "@/lib/types";

type NavLevel = "board" | "class" | "state" | "subject" | "chapter" | "topic" | "concept";

function LearnPageContent() {
  const searchParams = useSearchParams();
  const initialQuery = searchParams.get("q") || "";
  const [activeTab, setActiveTab] = useState<"curriculum" | "textbooks">(
    initialQuery ? "textbooks" : "curriculum"
  );
  const [level, setLevel] = useState<NavLevel>("board");
  const [boards, setBoards] = useState<CurriculumBoard[]>([]);
  const [states, setStates] = useState<StateBoard[]>([]);
  const [subjects, setSubjects] = useState<CurriculumSubject[]>([]);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [topics, setTopics] = useState<Topic[]>([]);
  const [concepts, setConcepts] = useState<Concept[]>([]);

  const [selectedBoard, setSelectedBoard] = useState<CurriculumBoard | null>(null);
  const [selectedClass, setSelectedClass] = useState<number | null>(null);
  const [selectedState, setSelectedState] = useState<StateBoard | null>(null);
  const [selectedSubject, setSelectedSubject] = useState<CurriculumSubject | null>(null);
  const [selectedChapter, setSelectedChapter] = useState<Chapter | null>(null);
  const [selectedTopic, setSelectedTopic] = useState<Topic | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSubjects = useCallback(
    async (boardCode: Board, classNum: number, stateCode?: string | null) => {
      setLoading(true);
      setError(null);
      try {
        const list = await curriculumApi.getSubjects({
          classLevel: classNum,
          board: boardCode,
          state: stateCode,
        });
        setSubjects(list);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load subjects");
      } finally {
        setLoading(false);
      }
    },
    []
  );

  // Initialize from student profile + boards
  useEffect(() => {
    let active = true;
    async function init() {
      setLoading(true);
      setError(null);
      try {
        const allBoards = (await curriculumApi.getBoards()).filter(
          (b) => b.code !== "OTHER"
        );
        if (!active) return;
        setBoards(allBoards);

        try {
          const profile = await getStudentProfile();
          if (!active) return;
          if (profile.education_level !== "others" && profile.board) {
            const classNum = parseInt(
              profile.education_level.replace("class_", ""),
              10
            );
            const matchedBoard =
              allBoards.find((b) => b.code === profile.board) || null;
            if (matchedBoard && !Number.isNaN(classNum)) {
              setSelectedBoard(matchedBoard);
              setSelectedClass(classNum);
              if (profile.board === "STATE_BOARD" && profile.board_region) {
                const stateList = await curriculumApi.getStates();
                if (!active) return;
                setStates(stateList);
                const matchedState =
                  stateList.find((s) => s.code === profile.board_region) || null;
                setSelectedState(matchedState);
              }
              await loadSubjects(
                matchedBoard.code,
                classNum,
                profile.board_region
              );
              setLevel("subject");
              return;
            }
          }
        } catch {
          // No profile yet or Others — fall back cleanly to board selector
        }
        setLevel("board");
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load curriculum");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    init();
    return () => {
      active = false;
    };
  }, [loadSubjects]);

  async function handleSelectBoard(board: CurriculumBoard) {
    setSelectedBoard(board);
    setSelectedClass(null);
    setSelectedState(null);
    setSelectedSubject(null);
    setSelectedChapter(null);
    setSelectedTopic(null);
    setLevel("class");
  }

  async function handleSelectClass(classNum: number) {
    setSelectedClass(classNum);
    setSelectedSubject(null);
    setSelectedChapter(null);
    setSelectedTopic(null);
    if (!selectedBoard) return;
    if (selectedBoard.code === "STATE_BOARD" && !selectedState) {
      setLoading(true);
      setError(null);
      try {
        const list = await curriculumApi.getStates();
        setStates(list);
        setLevel("state");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load states");
      } finally {
        setLoading(false);
      }
      return;
    }
    await loadSubjects(selectedBoard.code, classNum, selectedState?.code);
    setLevel("subject");
  }

  async function handleSelectState(state: StateBoard) {
    setSelectedState(state);
    if (!selectedBoard || !selectedClass) return;
    await loadSubjects(selectedBoard.code, selectedClass, state.code);
    setLevel("subject");
  }

  async function handleSelectSubject(subject: CurriculumSubject) {
    setSelectedSubject(subject);
    setSelectedChapter(null);
    setSelectedTopic(null);
    setLoading(true);
    setError(null);
    try {
      const list = await curriculumApi.getChapters(subject.code);
      setChapters(list);
      setLevel("chapter");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load chapters");
    } finally {
      setLoading(false);
    }
  }

  async function handleSelectChapter(chapter: Chapter) {
    setSelectedChapter(chapter);
    setSelectedTopic(null);
    setLoading(true);
    setError(null);
    try {
      const list = await curriculumApi.getTopics(chapter.id);
      setTopics(list);
      setLevel("topic");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load topics");
    } finally {
      setLoading(false);
    }
  }

  async function handleSelectTopic(topic: Topic) {
    setSelectedTopic(topic);
    setLoading(true);
    setError(null);
    try {
      const list = await curriculumApi.getConcepts(topic.id);
      setConcepts(list);
      setLevel("concept");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load concepts");
    } finally {
      setLoading(false);
    }
  }

  // Breadcrumb navigation
  const breadcrumbs: { label: string; onClick?: () => void }[] = [
    {
      label: "All Boards",
      onClick: () => {
        setSelectedBoard(null);
        setSelectedClass(null);
        setSelectedState(null);
        setSelectedSubject(null);
        setSelectedChapter(null);
        setSelectedTopic(null);
        setLevel("board");
      },
    },
  ];
  if (selectedBoard) {
    breadcrumbs.push({
      label: selectedBoard.name,
      onClick: () => {
        setSelectedClass(null);
        setSelectedState(null);
        setSelectedSubject(null);
        setSelectedChapter(null);
        setSelectedTopic(null);
        setLevel("class");
      },
    });
  }
  if (selectedClass !== null) {
    breadcrumbs.push({
      label: `Class ${selectedClass}`,
      onClick: () => {
        setSelectedSubject(null);
        setSelectedChapter(null);
        setSelectedTopic(null);
        if (selectedBoard?.code === "STATE_BOARD" && !selectedState) {
          setLevel("state");
        } else if (selectedBoard) {
          loadSubjects(selectedBoard.code, selectedClass, selectedState?.code);
          setLevel("subject");
        }
      },
    });
  }
  if (selectedState) {
    breadcrumbs.push({
      label: selectedState.name,
      onClick: () => {
        setSelectedSubject(null);
        setSelectedChapter(null);
        setSelectedTopic(null);
        if (selectedBoard && selectedClass) {
          loadSubjects(selectedBoard.code, selectedClass, selectedState.code);
          setLevel("subject");
        }
      },
    });
  }
  if (selectedSubject) {
    breadcrumbs.push({
      label: selectedSubject.name,
      onClick: () => {
        setSelectedChapter(null);
        setSelectedTopic(null);
        setLevel("chapter");
      },
    });
  }
  if (selectedChapter) {
    breadcrumbs.push({
      label: selectedChapter.name,
      onClick: () => {
        setSelectedTopic(null);
        setLevel("topic");
      },
    });
  }
  if (selectedTopic) {
    breadcrumbs.push({ label: selectedTopic.name });
  }

  return (
    <>
      <Header title="Learn" />
      <div className="px-4 md:px-6 py-6 md:py-8 max-w-6xl mx-auto animate-fade-in space-y-6">
        {/* Section Tabs: Existing Curriculum Explorer + Centralized Textbook Library */}
        <div className="flex flex-wrap items-center gap-2 border-b border-surface-200 dark:border-surface-800 pb-3">
          <button
            type="button"
            onClick={() => setActiveTab("curriculum")}
            className={`px-4 py-2 rounded-xl text-sm font-semibold transition-colors cursor-pointer ${
              activeTab === "curriculum"
                ? "bg-primary-600 text-white"
                : "text-surface-600 dark:text-surface-300 hover:bg-surface-100 dark:hover:bg-surface-800"
            }`}
          >
            Curriculum Explorer
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("textbooks")}
            className={`px-4 py-2 rounded-xl text-sm font-semibold transition-colors cursor-pointer ${
              activeTab === "textbooks"
                ? "bg-primary-600 text-white"
                : "text-surface-600 dark:text-surface-300 hover:bg-surface-100 dark:hover:bg-surface-800"
            }`}
          >
            Textbook Library
          </button>
        </div>

        {activeTab === "textbooks" ? (
          <TextbookLibrary
            key={initialQuery || "default"}
            defaultBoard={selectedBoard?.code || null}
            defaultState={selectedState?.code || null}
            defaultClass={selectedClass}
            initialQuery={initialQuery}
          />
        ) : (
        <>
        {/* Sample curriculum honesty banner */}
        <div className="rounded-xl px-4 py-2.5 bg-primary-50 dark:bg-primary-950/60 border border-primary-200 dark:border-primary-800 text-xs text-primary-800 dark:text-primary-200 flex items-center justify-between gap-3">
          <span>
            Showing structured <strong>sample curriculum seed data</strong> (Board → Class → Subject → Chapter → Topic → Concept). It is not a verified official syllabus.
          </span>
        </div>

        {/* Breadcrumbs */}
        <nav aria-label="Curriculum breadcrumb" className="flex flex-wrap items-center gap-2 text-sm">
          {breadcrumbs.map((crumb, idx) => (
            <span key={`${crumb.label}-${idx}`} className="flex items-center gap-2">
              {idx > 0 && <span className="text-surface-400">/</span>}
              {crumb.onClick && idx < breadcrumbs.length - 1 ? (
                <button
                  type="button"
                  onClick={crumb.onClick}
                  className="text-surface-500 dark:text-surface-400 hover:text-primary-600 dark:hover:text-primary-400 transition-colors cursor-pointer"
                >
                  {crumb.label}
                </button>
              ) : (
                <span className="font-semibold text-surface-900 dark:text-white">
                  {crumb.label}
                </span>
              )}
            </span>
          ))}
        </nav>

        {error && (
          <ErrorState
            message={error}
            onRetry={() => {
              setError(null);
              if (selectedBoard && selectedClass && level === "subject") {
                loadSubjects(selectedBoard.code, selectedClass, selectedState?.code);
              }
            }}
          />
        )}

        {loading ? (
          <div className="py-12">
            <LoadingSpinner size="lg" label="Loading curriculum…" />
          </div>
        ) : (
          <>
            {level === "board" && (
              <section>
                <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                  Choose Education Board
                </h2>
                <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
                  Select a board to explore its class hierarchy
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  {boards.map((board) => (
                    <button
                      key={board.code}
                      type="button"
                      onClick={() => handleSelectBoard(board)}
                      className="p-6 rounded-2xl border-2 border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-primary-400 dark:hover:border-primary-500 transition-all text-left cursor-pointer"
                    >
                      <h3 className="text-lg font-bold text-surface-900 dark:text-white mb-1">
                        {board.name}
                      </h3>
                      <p className="text-xs text-surface-500 dark:text-surface-400">
                        {board.description || "Browse classes and subjects"}
                      </p>
                    </button>
                  ))}
                </div>
              </section>
            )}

            {level === "class" && selectedBoard && (
              <section>
                <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                  {selectedBoard.name} — Select Class
                </h2>
                <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
                  Choose a class between 1 and 12
                </p>
                <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
                  {Array.from({ length: 12 }, (_, i) => i + 1).map((cls) => (
                    <button
                      key={cls}
                      type="button"
                      onClick={() => handleSelectClass(cls)}
                      className="p-4 rounded-xl border-2 border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-primary-400 dark:hover:border-primary-500 font-semibold text-surface-900 dark:text-white transition-all cursor-pointer"
                    >
                      Class {cls}
                    </button>
                  ))}
                </div>
              </section>
            )}

            {level === "state" && (
              <section>
                <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                  Select State Board
                </h2>
                <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
                  Subjects adapt to the selected state when configured
                </p>
                <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3 max-h-[60vh] overflow-y-auto pr-1">
                  {states.map((st) => (
                    <button
                      key={st.code}
                      type="button"
                      onClick={() => handleSelectState(st)}
                      className="p-3.5 rounded-xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-primary-400 dark:hover:border-primary-500 text-left transition-all cursor-pointer"
                    >
                      <p className="font-medium text-sm text-surface-900 dark:text-white">
                        {st.name}
                      </p>
                      <p className="text-xs text-surface-400">{st.code}</p>
                    </button>
                  ))}
                </div>
              </section>
            )}

            {level === "subject" && (
              <section>
                <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                  Subjects
                </h2>
                {subjects.length === 0 ? (
                  <EmptyState
                    title="No subjects available"
                    message="No sample subjects were found for this board, class, and state combination."
                  />
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                    {subjects.map((subject) => (
                      <button
                        key={subject.code}
                        type="button"
                        onClick={() => handleSelectSubject(subject)}
                        className="p-5 rounded-2xl border-2 border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-primary-400 dark:hover:border-primary-500 text-left transition-all cursor-pointer"
                      >
                        <div className="w-10 h-10 rounded-xl gradient-primary text-white font-bold flex items-center justify-center mb-3">
                          {subject.name.charAt(0)}
                        </div>
                        <h3 className="font-semibold text-surface-900 dark:text-white">
                          {subject.name}
                        </h3>
                        <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
                          {subject.category || "Subject"} · View chapters →
                        </p>
                      </button>
                    ))}
                  </div>
                )}
              </section>
            )}

            {level === "chapter" && selectedSubject && (
              <section>
                <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                  {selectedSubject.name} — Chapters
                </h2>
                {chapters.length === 0 ? (
                  <EmptyState
                    title="No chapters seeded yet"
                    message="Sample chapters have not been added for this subject yet. You can add them through the centralized CurriculumService seed."
                  />
                ) : (
                  <div className="space-y-3">
                    {chapters.map((chapter, idx) => (
                      <button
                        key={chapter.id}
                        type="button"
                        onClick={() => handleSelectChapter(chapter)}
                        className="w-full p-5 rounded-2xl border-2 border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-primary-400 dark:hover:border-primary-500 text-left flex items-center gap-4 transition-all cursor-pointer"
                      >
                        <span className="w-10 h-10 rounded-xl bg-primary-50 dark:bg-primary-950 text-primary-700 dark:text-primary-300 font-bold flex items-center justify-center flex-shrink-0">
                          {idx + 1}
                        </span>
                        <div className="flex-1 min-w-0">
                          <h3 className="font-semibold text-surface-900 dark:text-white">
                            {chapter.name}
                          </h3>
                          {chapter.description && (
                            <p className="text-sm text-surface-500 dark:text-surface-400 truncate">
                              {chapter.description}
                            </p>
                          )}
                        </div>
                        <span className="text-xs text-surface-400">Topics →</span>
                      </button>
                    ))}
                  </div>
                )}
              </section>
            )}

            {level === "topic" && selectedChapter && (
              <section>
                <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                  {selectedChapter.name} — Topics
                </h2>
                {topics.length === 0 ? (
                  <EmptyState
                    title="No topics seeded yet"
                    message="No sample topics are available for this chapter yet."
                  />
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    {topics.map((topic, idx) => (
                      <button
                        key={topic.id}
                        type="button"
                        onClick={() => handleSelectTopic(topic)}
                        className="p-5 rounded-2xl border-2 border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-accent-400 dark:hover:border-accent-500 text-left flex items-start gap-4 transition-all cursor-pointer"
                      >
                        <span className="w-9 h-9 rounded-xl bg-accent-100 dark:bg-accent-950 text-accent-700 dark:text-accent-300 font-bold flex items-center justify-center flex-shrink-0">
                          {idx + 1}
                        </span>
                        <div className="flex-1 min-w-0">
                          <h3 className="font-semibold text-surface-900 dark:text-white">
                            {topic.name}
                          </h3>
                          {topic.description && (
                            <p className="text-xs text-surface-500 dark:text-surface-400 mt-1">
                              {topic.description}
                            </p>
                          )}
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </section>
            )}

            {level === "concept" && selectedTopic && (
              <section>
                <h2 className="text-2xl font-bold text-surface-900 dark:text-white mb-2">
                  {selectedTopic.name} — Concepts
                </h2>
                {concepts.length === 0 ? (
                  <EmptyState
                    title="No concepts seeded yet"
                    message="No sample concepts are defined for this topic yet."
                  />
                ) : (
                  <div className="space-y-3">
                    {concepts.map((concept) => (
                      <div
                        key={concept.id}
                        className="p-5 rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900"
                      >
                        <div className="flex items-start justify-between gap-4">
                          <div>
                            <h3 className="font-semibold text-surface-900 dark:text-white">
                              {concept.name}
                            </h3>
                            {concept.description && (
                              <p className="text-sm text-surface-600 dark:text-surface-400 mt-1">
                                {concept.description}
                              </p>
                            )}
                          </div>
                          {concept.is_sample && (
                            <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-surface-100 dark:bg-surface-800 text-surface-500 dark:text-surface-400 flex-shrink-0">
                              Sample
                            </span>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            )}
          </>
        )}
        </>
        )}
      </div>
    </>
  );
}

export default function LearnPage() {
  return (
    <Suspense fallback={<LoadingSpinner size="md" label="Loading curriculum…" className="py-16" />}>
      <LearnPageContent />
    </Suspense>
  );
}
