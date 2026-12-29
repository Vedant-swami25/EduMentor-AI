"use client";

/* ============================================
   EduMentorAI — Learn Section
   Primary learning library powered by the centralized
   Textbook Library with automatic student profile defaults.
   ============================================ */

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Header from "@/components/dashboard/Header";
import TextbookLibrary from "@/components/learn/TextbookLibrary";
import LoadingSpinner from "@/components/ui/LoadingSpinner";
import { getStudentProfile } from "@/lib/api/learner";

interface ProfileDefaults {
  board: string | null;
  state: string | null;
  classLevel: number | null;
}

const EMPTY_DEFAULTS: ProfileDefaults = {
  board: null,
  state: null,
  classLevel: null,
};

function LearnPageContent() {
  const searchParams = useSearchParams();
  const initialQuery = searchParams.get("q") || "";

  const [defaults, setDefaults] = useState<ProfileDefaults>(EMPTY_DEFAULTS);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let active = true;

    async function loadProfileDefaults() {
      try {
        const profile = await getStudentProfile();
        if (!active) return;

        const board =
          profile.board && profile.board !== "OTHER" ? profile.board : null;
        const parsedClass =
          profile.education_level && profile.education_level.startsWith("class_")
            ? parseInt(profile.education_level.replace("class_", ""), 10)
            : NaN;
        const classLevel =
          !Number.isNaN(parsedClass) && parsedClass >= 1 && parsedClass <= 12
            ? parsedClass
            : null;
        const state =
          board === "STATE_BOARD" && profile.board_region
            ? profile.board_region
            : null;

        setDefaults({ board, state, classLevel });
      } catch {
        // No profile saved yet — open Textbook Library with all verified resources.
      } finally {
        if (active) setReady(true);
      }
    }

    loadProfileDefaults();
    return () => {
      active = false;
    };
  }, []);

  return (
    <>
      <Header title="Learn" />
      <div className="px-4 md:px-6 py-6 md:py-8 max-w-6xl mx-auto animate-fade-in">
        {!ready ? (
          <div className="py-12">
            <LoadingSpinner size="lg" label="Loading textbook library…" />
          </div>
        ) : (
          <TextbookLibrary
            key={`${defaults.board || "all"}-${defaults.state || "all"}-${defaults.classLevel || "all"}-${initialQuery || "default"}`}
            defaultBoard={defaults.board}
            defaultState={defaults.state}
            defaultClass={defaults.classLevel}
            initialQuery={initialQuery}
          />
        )}
      </div>
    </>
  );
}

export default function LearnPage() {
  return (
    <Suspense
      fallback={
        <LoadingSpinner
          size="md"
          label="Loading textbook library…"
          className="py-16"
        />
      }
    >
      <LearnPageContent />
    </Suspense>
  );
}
