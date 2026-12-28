/* ============================================
   EduMentorAI — Textbook Library API Client
   Aligned with /api/v1/textbooks/* routes.
   ============================================ */

import { apiClient } from "./client";

export type TextbookAccessType =
  | "official_external_link"
  | "authorized_pdf"
  | "authorized_embedded_reader"
  | "publisher_purchase_link"
  | "metadata_only";

export interface TextbookSource {
  id: string;
  code: string;
  board_code: "CBSE" | "ICSE" | "STATE_BOARD";
  state_code?: string | null;
  name: string;
  official_url: string;
  catalog_url?: string | null;
  integration_status: "verified" | "registry_only" | "unavailable";
  copyright_summary: string;
  redistribution_allowed: boolean;
  embedding_allowed: boolean;
  automated_sync_allowed: boolean;
  is_active: boolean;
  last_synced_at?: string | null;
  last_sync_status?: string | null;
}

export interface TextbookChapter {
  id: string;
  textbook_id: string;
  chapter_number: number;
  title: string;
  description?: string | null;
  topics_json: string[];
  official_chapter_url?: string | null;
  start_page?: number | null;
  is_sample: boolean;
}

export interface TextbookSummary {
  id: string;
  source_code: string;
  board_code: "CBSE" | "ICSE" | "STATE_BOARD";
  state_code?: string | null;
  class_level: number;
  subject_code?: string | null;
  subject_name: string;
  medium: string;
  title: string;
  edition?: string | null;
  syllabus_year?: string | null;
  publisher?: string | null;
  cover_image_url?: string | null;
  source_name: string;
  official_source_url: string;
  document_url?: string | null;
  access_type: TextbookAccessType;
  copyright_status: string;
  redistribution_allowed: boolean;
  embedding_allowed: boolean;
  download_allowed: boolean;
  chapter_count?: number | null;
  availability_status: "available" | "link_verified" | "unverified" | "unavailable";
  metadata_verified_at?: string | null;
  last_checked_at?: string | null;
}

export interface TextbookDetail extends TextbookSummary {
  chapters: TextbookChapter[];
}

export interface TextbookListPayload {
  items: TextbookSummary[];
  total: number;
  page: number;
  page_size: number;
  available_mediums: string[];
  available_years: string[];
}

export interface TextbookFilters {
  board?: string;
  state?: string;
  class_level?: number;
  subject?: string;
  medium?: string;
  syllabus_year?: string;
  q?: string;
  page?: number;
  page_size?: number;
}

export async function listTextbookSources(params?: {
  board?: string;
  state?: string;
}): Promise<TextbookSource[]> {
  const qs = new URLSearchParams();
  if (params?.board) qs.set("board", params.board);
  if (params?.state) qs.set("state", params.state);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiClient.get<TextbookSource[]>(`/api/v1/textbooks/sources${suffix}`, {
    noAuth: true,
  });
}

export async function listTextbooks(filters: TextbookFilters = {}): Promise<TextbookListPayload> {
  const qs = new URLSearchParams();
  if (filters.board) qs.set("board", filters.board);
  if (filters.state) qs.set("state", filters.state);
  if (filters.class_level) qs.set("class_level", String(filters.class_level));
  if (filters.subject) qs.set("subject", filters.subject);
  if (filters.medium) qs.set("medium", filters.medium);
  if (filters.syllabus_year) qs.set("syllabus_year", filters.syllabus_year);
  if (filters.q) qs.set("q", filters.q);
  if (filters.page) qs.set("page", String(filters.page));
  if (filters.page_size) qs.set("page_size", String(filters.page_size));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiClient.get<TextbookListPayload>(`/api/v1/textbooks${suffix}`, {
    noAuth: true,
  });
}

export async function getTextbookDetail(textbookId: string): Promise<TextbookDetail> {
  return apiClient.get<TextbookDetail>(
    `/api/v1/textbooks/${encodeURIComponent(textbookId)}`,
    { noAuth: true }
  );
}
