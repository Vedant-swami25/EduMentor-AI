"use client";

/* ============================================
   EduMentorAI — Onboarding Complete
   ============================================ */

import { useEffect, useState } from "react";

interface OnboardingCompleteProps {
  isGenerating: boolean;
  error: string | null;
  onRetry: () => void;
}

export default function OnboardingComplete({
  isGenerating,
  error,
  onRetry,
}: OnboardingCompleteProps) {
  const [showCheck, setShowCheck] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setShowCheck(true), 500);
    return () => clearTimeout(timer);
  }, []);

  return (
    <div className="flex flex-col items-center justify-center text-center py-8 animate-fade-in">
      {/* Success animation */}
      <div className="relative mb-6">
        <div
          className={`
            w-20 h-20 rounded-full flex items-center justify-center
            transition-all duration-700
            ${showCheck ? "bg-accent-500 scale-100" : "bg-surface-200 scale-90"}
          `}
        >
          <svg
            className={`w-10 h-10 text-white transition-opacity duration-500 ${showCheck ? "opacity-100" : "opacity-0"}`}
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth="2.5"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M5 13l4 4L19 7"
              style={{
                strokeDasharray: 24,
                strokeDashoffset: showCheck ? 0 : 24,
                transition: "stroke-dashoffset 0.6s ease-out 0.3s",
              }}
            />
          </svg>
        </div>
        {/* Decorative rings */}
        {showCheck && (
          <>
            <div className="absolute inset-[-8px] rounded-full border-2 border-accent-300/40 animate-scale-in" />
            <div className="absolute inset-[-16px] rounded-full border border-accent-200/30 animate-scale-in" style={{ animationDelay: "0.1s" }} />
          </>
        )}
      </div>

      <h2 className="text-2xl font-bold text-surface-900 mb-2">
        You&apos;re all set! 🎉
      </h2>

      {error ? (
        <div className="space-y-3">
          <p className="text-sm text-danger-500">{error}</p>
          <button
            onClick={onRetry}
            className="px-4 py-2 rounded-xl bg-primary-600 text-white text-sm font-medium hover:bg-primary-700 transition-colors"
          >
            Try again
          </button>
        </div>
      ) : isGenerating ? (
        <div className="space-y-3">
          <p className="text-surface-600">
            Preparing your personalized learning path…
          </p>
          <div className="flex items-center justify-center gap-1.5">
            {[0, 1, 2].map((i) => (
              <div
                key={i}
                className="w-2 h-2 rounded-full bg-primary-500 animate-bounce-gentle"
                style={{ animationDelay: `${i * 0.15}s` }}
              />
            ))}
          </div>
        </div>
      ) : (
        <p className="text-surface-600">
          Redirecting to your dashboard…
        </p>
      )}
    </div>
  );
}
