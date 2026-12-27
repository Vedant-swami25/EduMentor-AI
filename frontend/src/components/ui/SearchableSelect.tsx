"use client";

/* ============================================
   EduMentorAI — Searchable Select Component
   ============================================ */

import { useState, useRef, useEffect, useId, type KeyboardEvent } from "react";

interface Option {
  value: string;
  label: string;
}

interface SearchableSelectProps {
  options: Option[];
  value: string | null;
  onChange: (value: string) => void;
  placeholder?: string;
  label?: string;
  error?: string;
  disabled?: boolean;
  /** aria label for the listbox */
  ariaLabel?: string;
}

export default function SearchableSelect({
  options,
  value,
  onChange,
  placeholder = "Search…",
  label,
  error,
  disabled = false,
  ariaLabel,
}: SearchableSelectProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [highlightIndex, setHighlightIndex] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const componentId = useId();
  const listboxId = `${componentId}-listbox`;

  const filtered = options.filter((opt) =>
    opt.label.toLowerCase().includes(search.toLowerCase())
  );

  const selectedLabel = options.find((o) => o.value === value)?.label || "";

  // Close on outside click
  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  // Scroll highlighted item into view
  useEffect(() => {
    if (isOpen && listRef.current) {
      const item = listRef.current.children[highlightIndex] as HTMLElement | undefined;
      item?.scrollIntoView({ block: "nearest" });
    }
  }, [highlightIndex, isOpen]);

  function handleKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (!isOpen && (e.key === "ArrowDown" || e.key === "Enter")) {
      setIsOpen(true);
      return;
    }

    if (isOpen) {
      switch (e.key) {
        case "ArrowDown":
          e.preventDefault();
          setHighlightIndex((i) => Math.min(i + 1, filtered.length - 1));
          break;
        case "ArrowUp":
          e.preventDefault();
          setHighlightIndex((i) => Math.max(i - 1, 0));
          break;
        case "Enter":
          e.preventDefault();
          if (filtered[highlightIndex]) {
            onChange(filtered[highlightIndex].value);
            setSearch("");
            setIsOpen(false);
          }
          break;
        case "Escape":
          setIsOpen(false);
          setSearch("");
          break;
      }
    }
  }

  return (
    <div ref={containerRef} className="relative space-y-1.5">
      {label && (
        <label className="block text-sm font-medium text-surface-700">
          {label}
        </label>
      )}
      <div className="relative">
        <input
          ref={inputRef}
          type="text"
          role="combobox"
          aria-expanded={isOpen}
          aria-controls={listboxId}
          aria-haspopup="listbox"
          aria-label={ariaLabel || label}
          disabled={disabled}
          value={isOpen ? search : selectedLabel}
          placeholder={placeholder}
          onClick={() => {
            if (!disabled) {
              setIsOpen(true);
              setSearch("");
            }
          }}
          onChange={(e) => {
            setSearch(e.target.value);
            setHighlightIndex(0);
            if (!isOpen) setIsOpen(true);
          }}
          onKeyDown={handleKeyDown}
          className={`
            w-full px-4 py-2.5 pr-10 rounded-xl border bg-white text-surface-900
            placeholder:text-surface-400 transition-all duration-200
            focus:outline-none focus:ring-4
            disabled:bg-surface-100 disabled:cursor-not-allowed disabled:opacity-60
            ${error
              ? "border-danger-400 focus:border-danger-500 focus:ring-danger-500/20"
              : "border-surface-300 focus:border-primary-500 focus:ring-primary-500/20"
            }
          `.trim()}
        />
        <svg
          className={`absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-surface-400 transition-transform duration-200 ${isOpen ? "rotate-180" : ""}`}
          fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2"
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </svg>
      </div>

      {isOpen && (
        <ul
          ref={listRef}
          id={listboxId}
          role="listbox"
          aria-label={ariaLabel || label || "Options"}
          className="absolute z-50 w-full mt-1 max-h-60 overflow-auto rounded-xl border border-surface-200 bg-white shadow-xl shadow-surface-900/10 py-1 scrollbar-hide"
        >
          {filtered.length === 0 ? (
            <li className="px-4 py-3 text-sm text-surface-400 text-center">
              No results found
            </li>
          ) : (
            filtered.map((opt, i) => (
              <li
                key={opt.value}
                role="option"
                aria-selected={opt.value === value}
                className={`
                  px-4 py-2.5 text-sm cursor-pointer transition-colors duration-100
                  ${i === highlightIndex ? "bg-primary-50 text-primary-700" : "text-surface-700 hover:bg-surface-50"}
                  ${opt.value === value ? "font-medium" : ""}
                `}
                onClick={() => {
                  onChange(opt.value);
                  setSearch("");
                  setIsOpen(false);
                  inputRef.current?.focus();
                }}
                onMouseEnter={() => setHighlightIndex(i)}
              >
                {opt.label}
              </li>
            ))
          )}
        </ul>
      )}

      {error && (
        <p className="text-sm text-danger-500" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
