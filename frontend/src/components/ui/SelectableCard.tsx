"use client";

/* ============================================
   EduMentorAI — Selectable Card Component
   ============================================ */

import type { ReactNode, KeyboardEvent } from "react";

interface SelectableCardProps {
  /** Unique value for this card */
  value: string;
  /** Whether this card is currently selected */
  selected: boolean;
  /** Callback when card is clicked/selected */
  onSelect: (value: string) => void;
  /** Whether the card is disabled */
  disabled?: boolean;
  /** Main label */
  label: string;
  /** Optional description below label */
  description?: string;
  /** Optional icon or emoji */
  icon?: ReactNode;
  /** Size variant */
  size?: "sm" | "md" | "lg";
  /** Additional class names */
  className?: string;
}

const sizeClasses = {
  sm: "px-3 py-2 text-sm",
  md: "px-4 py-3.5 text-base",
  lg: "px-5 py-5 text-lg",
};

export default function SelectableCard({
  value,
  selected,
  onSelect,
  disabled = false,
  label,
  description,
  icon,
  size = "md",
  className = "",
}: SelectableCardProps) {
  function handleKeyDown(e: KeyboardEvent) {
    if (disabled) return;
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onSelect(value);
    }
  }

  return (
    <button
      type="button"
      role="option"
      aria-selected={selected}
      aria-disabled={disabled}
      tabIndex={disabled ? -1 : 0}
      onClick={() => !disabled && onSelect(value)}
      onKeyDown={handleKeyDown}
      className={`
        group relative w-full text-left rounded-2xl border-2
        transition-all duration-200 ease-out cursor-pointer
        focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary-500
        ${sizeClasses[size]}
        ${
          selected
            ? "border-primary-500 bg-primary-50 shadow-md shadow-primary-500/10 ring-1 ring-primary-500/20"
            : "border-surface-200 bg-white hover:border-surface-300 hover:shadow-sm"
        }
        ${
          disabled
            ? "opacity-50 cursor-not-allowed hover:border-surface-200 hover:shadow-none"
            : ""
        }
        ${className}
      `.trim()}
    >
      <div className="flex items-center gap-3">
        {icon && (
          <span
            className={`
              text-xl flex-shrink-0 transition-transform duration-200
              ${selected ? "scale-110" : "group-hover:scale-105"}
            `}
          >
            {icon}
          </span>
        )}
        <div className="flex-1 min-w-0">
          <span
            className={`
              block font-medium transition-colors duration-200
              ${selected ? "text-primary-700" : "text-surface-800"}
            `}
          >
            {label}
          </span>
          {description && (
            <span className="block mt-0.5 text-sm text-surface-500 truncate">
              {description}
            </span>
          )}
        </div>
        {/* Selection indicator */}
        <div
          className={`
            flex-shrink-0 w-5 h-5 rounded-full border-2
            flex items-center justify-center transition-all duration-200
            ${
              selected
                ? "border-primary-500 bg-primary-500"
                : "border-surface-300 group-hover:border-surface-400"
            }
          `}
        >
          {selected && (
            <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="3">
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
            </svg>
          )}
        </div>
      </div>
    </button>
  );
}
