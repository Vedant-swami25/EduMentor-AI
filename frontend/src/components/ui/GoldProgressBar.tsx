"use client";

/* ============================================
   EduMentorAI — Premium Gold Progress Bar
   Animated width fill with luxury gold glow
   ============================================ */

import { useEffect, useState } from "react";

interface GoldProgressBarProps {
  value: number;
  className?: string;
  trackClassName?: string;
  heightClassName?: string;
  ariaLabel?: string;
}

export default function GoldProgressBar({
  value,
  className = "",
  trackClassName = "",
  heightClassName = "h-[6px]",
  ariaLabel = "Progress",
}: GoldProgressBarProps) {
  const clamped = Math.max(0, Math.min(100, Number.isFinite(value) ? value : 0));
  const [animatedWidth, setAnimatedWidth] = useState(0);

  useEffect(() => {
    const id = requestAnimationFrame(() => setAnimatedWidth(clamped));
    return () => cancelAnimationFrame(id);
  }, [clamped]);

  return (
    <div
      role="progressbar"
      aria-valuenow={Math.round(clamped)}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={ariaLabel}
      className={`w-full overflow-hidden rounded-full bg-surface-200 dark:bg-white/5 ${heightClassName} ${trackClassName} ${className}`}
    >
      <div
        className="h-full rounded-full gold-progress-fill"
        style={{
          width: `${animatedWidth}%`,
          transition: "width 2s cubic-bezier(0.16, 1, 0.3, 1)",
        }}
      />
    </div>
  );
}
