"use client";

/* ============================================
   Edumentor AI — Auto-Generated Learning Library Section
   Automatically displays generated notes & video lessons
   chronologically alongside uploaded documents (zero duplicates).
   ============================================ */

import { useEffect, useState } from "react";
import Link from "next/link";
import { useToast } from "@/components/ui/Toast";
import { fetchAuthenticatedMediaBlobUrl } from "@/lib/api/media";
import {
  listUnifiedLibrary,
  type LibraryResourceItem,
} from "@/lib/api/teaching";

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString(undefined, {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "—";
  }
}

export default function GeneratedLibrarySection() {
  const { addToast } = useToast();
  const [items, setItems] = useState<LibraryResourceItem[]>([]);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    listUnifiedLibrary()
      .then((res) => {
        if (cancelled) return;
        const generated = (res.items || []).filter((i) => i.origin === "generated");
        setItems(generated);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleDownload(item: LibraryResourceItem) {
    if (!item.download_path) return;
    setDownloadingId(item.id);
    try {
      const url = await fetchAuthenticatedMediaBlobUrl(item.download_path);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${item.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 48) || "video-lesson"}.mp4`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      addToast("error", "Could not download this video right now.");
    } finally {
      setDownloadingId(null);
    }
  }

  if (items.length === 0) return null;

  return (
    <section className="rounded-3xl glass-luxury p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#b8921f] dark:text-[#d4af37]">
            Automatically Saved
          </p>
          <h2 className="font-serif text-xl font-semibold text-surface-900 dark:text-white mt-0.5">
            Your Generated Notes &amp; Video Lessons
          </h2>
        </div>
        <span className="text-xs text-surface-500 dark:text-slate-400">
          {items.length} item(s)
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
        {items.map((item) => (
          <article
            key={item.id}
            className="p-4 rounded-2xl border border-surface-200 dark:border-white/[0.08] bg-white/70 dark:bg-white/[0.02] flex flex-col justify-between gap-3"
          >
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase ${
                    item.content_type === "video"
                      ? "bg-[#d4af37]/20 text-[#b8921f] dark:text-[#f9d976]"
                      : "bg-indigo-100 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300"
                  }`}
                >
                  {item.content_type === "video" ? "Video Lesson" : "Generated Notes"}
                </span>
                <span className="text-[10px] text-surface-500 dark:text-slate-400">
                  {formatDateTime(item.created_at)}
                </span>
              </div>
              <h3 className="text-sm font-semibold text-surface-900 dark:text-white line-clamp-2">
                {item.title}
              </h3>
              <p className="text-xs text-surface-500 dark:text-slate-400">
                {item.subtitle}
              </p>
            </div>

            <div className="flex items-center justify-between gap-2 pt-2 border-t border-surface-100 dark:border-white/[0.05] text-xs">
              <Link
                href={item.open_href}
                className="font-semibold text-[#b8921f] dark:text-[#d4af37] hover:underline"
              >
                Open →
              </Link>
              {item.download_path && (
                <button
                  type="button"
                  disabled={downloadingId === item.id}
                  onClick={() => void handleDownload(item)}
                  className="font-semibold text-surface-600 dark:text-slate-300 hover:text-[#d4af37] cursor-pointer disabled:opacity-50"
                >
                  {downloadingId === item.id ? "Downloading…" : "Download MP4"}
                </button>
              )}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
