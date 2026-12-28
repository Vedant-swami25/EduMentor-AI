"use client";

/* ============================================
   EduMentorAI — Luxury Gold Shimmer Button
   Pill-shaped button with -25deg light-sweep animation
   ============================================ */

import Link from "next/link";
import type { ReactNode } from "react";

interface ShimmerButtonProps {
  children: ReactNode;
  href?: string;
  onClick?: () => void;
  type?: "button" | "submit" | "reset";
  disabled?: boolean;
  className?: string;
}

const BASE_CLASSES =
  "shimmer-btn inline-flex items-center justify-center gap-2 rounded-full px-7 py-3.5 text-sm font-semibold tracking-wide text-[#0a0e14] cursor-pointer transition-transform duration-300 hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-60 disabled:cursor-not-allowed";

export default function ShimmerButton({
  children,
  href,
  onClick,
  type = "button",
  disabled = false,
  className = "",
}: ShimmerButtonProps) {
  if (href) {
    return (
      <Link href={href} className={`${BASE_CLASSES} ${className}`}>
        <span className="relative z-10 inline-flex items-center gap-2">{children}</span>
      </Link>
    );
  }

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`${BASE_CLASSES} ${className}`}
    >
      <span className="relative z-10 inline-flex items-center gap-2">{children}</span>
    </button>
  );
}
