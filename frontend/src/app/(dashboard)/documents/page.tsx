"use client";

import PhasePlaceholder from "@/components/dashboard/PhasePlaceholder";

export default function DocumentsPage() {
  return (
    <PhasePlaceholder
      title="Documents"
      phaseLabel="Planned for Phase 2"
      heading="Study Document Library"
      description="Document upload, OCR parsing, chunking, and grounded RAG Q&A are intentionally not active in Phase 1. The StorageService and Cloudflare R2 adapter foundations are prepared on the backend."
      plannedCapabilities={[
        "Secure PDF, DOCX, PPTX, and text uploads to Cloudflare R2",
        "Mistral OCR and structural heading/chapter extraction",
        "Semantic chunking and grounded citation-backed retrieval",
        "Strict per-student document isolation",
      ]}
      icon={
        <svg className="w-7 h-7" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.6">
          <path strokeLinecap="round" strokeLinejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" />
        </svg>
      }
    />
  );
}
