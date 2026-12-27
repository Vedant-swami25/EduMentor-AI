"use client";

/* ============================================
   EduMentorAI — Input Component
   ============================================ */

import { forwardRef, type InputHTMLAttributes, useId } from "react";

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
  /** Visual variant */
  variant?: "default" | "error" | "success";
}

const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, helperText, variant, className = "", id, ...props }, ref) => {
    const generatedId = useId();
    const inputId = id || generatedId;
    const errorId = `${inputId}-error`;
    const helperId = `${inputId}-helper`;

    const computedVariant = error ? "error" : variant || "default";

    const borderClasses = {
      default:
        "border-surface-300 dark:border-surface-700 focus:border-primary-500 focus:ring-primary-500/20",
      error:
        "border-danger-400 dark:border-danger-500 focus:border-danger-500 focus:ring-danger-500/20",
      success:
        "border-accent-400 dark:border-accent-500 focus:border-accent-500 focus:ring-accent-500/20",
    };

    return (
      <div className="space-y-1.5">
        {label && (
          <label
            htmlFor={inputId}
            className="block text-sm font-medium text-surface-700 dark:text-surface-200"
          >
            {label}
          </label>
        )}
        <input
          ref={ref}
          id={inputId}
          aria-invalid={computedVariant === "error" ? "true" : undefined}
          aria-describedby={
            error ? errorId : helperText ? helperId : undefined
          }
          className={`
            w-full px-4 py-2.5 rounded-xl border bg-white dark:bg-surface-950 text-surface-900 dark:text-white
            placeholder:text-surface-400 dark:placeholder:text-surface-500
            transition-all duration-200
            focus:outline-none focus:ring-4
            disabled:bg-surface-100 dark:disabled:bg-surface-900 disabled:cursor-not-allowed disabled:opacity-60
            ${borderClasses[computedVariant]}
            ${className}
          `.trim()}
          {...props}
        />
        {error && (
          <p id={errorId} className="text-sm text-danger-500 flex items-center gap-1" role="alert">
            <svg className="w-3.5 h-3.5 flex-shrink-0" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
            </svg>
            {error}
          </p>
        )}
        {helperText && !error && (
          <p id={helperId} className="text-sm text-surface-500">
            {helperText}
          </p>
        )}
      </div>
    );
  }
);

Input.displayName = "Input";

export default Input;
