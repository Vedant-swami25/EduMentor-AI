/* ============================================
   EduMentorAI — Curriculum API
   Single Source of Truth client for Board -> Class -> Subject -> Chapter -> Topic -> Concept
   ============================================ */

import { apiClient } from "./client";
import type {
  Board,
  Chapter,
  ClassLevelItem,
  Concept,
  CurriculumBoard,
  CurriculumSubject,
  StateBoard,
  Topic,
} from "@/lib/types";

export async function getBoards(): Promise<CurriculumBoard[]> {
  return apiClient.get<CurriculumBoard[]>("/api/v1/curriculum/boards", { noAuth: true });
}

export async function getStates(): Promise<StateBoard[]> {
  return apiClient.get<StateBoard[]>("/api/v1/curriculum/states?board=STATE_BOARD", {
    noAuth: true,
  });
}

export async function getClasses(board: Board): Promise<ClassLevelItem[]> {
  return apiClient.get<ClassLevelItem[]>(
    `/api/v1/curriculum/classes?board=${encodeURIComponent(board)}`,
    { noAuth: true }
  );
}

export async function getSubjects(params: {
  classLevel: number | string;
  board: Board | string;
  state?: string | null;
}): Promise<CurriculumSubject[]> {
  const numericClass =
    typeof params.classLevel === "number"
      ? params.classLevel
      : parseInt(params.classLevel.replace("class_", ""), 10);

  const searchParams = new URLSearchParams({
    class_level: String(numericClass),
    board: String(params.board),
  });
  if (params.state) {
    searchParams.set("state", params.state);
  }
  return apiClient.get<CurriculumSubject[]>(
    `/api/v1/curriculum/subjects?${searchParams.toString()}`,
    { noAuth: true }
  );
}

export async function getChapters(subjectCode: string): Promise<Chapter[]> {
  return apiClient.get<Chapter[]>(
    `/api/v1/curriculum/subjects/${encodeURIComponent(subjectCode)}/chapters`,
    { noAuth: true }
  );
}

export async function getTopics(chapterId: string): Promise<Topic[]> {
  return apiClient.get<Topic[]>(
    `/api/v1/curriculum/chapters/${encodeURIComponent(chapterId)}/topics`,
    { noAuth: true }
  );
}

export async function getConcepts(topicId: string): Promise<Concept[]> {
  return apiClient.get<Concept[]>(
    `/api/v1/curriculum/topics/${encodeURIComponent(topicId)}/concepts`,
    { noAuth: true }
  );
}
