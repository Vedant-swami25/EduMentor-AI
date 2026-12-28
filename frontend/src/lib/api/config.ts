/* ============================================
   EduMentorAI — Centralized API Base URL
   Single source of truth across all API clients.
   ============================================ */

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL && process.env.NEXT_PUBLIC_API_URL.trim().length > 0
    ? process.env.NEXT_PUBLIC_API_URL.trim().replace(/\/+$/, "")
    : "http://localhost:8000";
