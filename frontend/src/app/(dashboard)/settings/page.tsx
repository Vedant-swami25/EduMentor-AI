"use client";

import Header from "@/components/dashboard/Header";
import { useAuth } from "@/lib/auth/context";
import { useTheme, type Theme } from "@/lib/auth/ThemeProvider";
import { updateStudentProfile } from "@/lib/api/learner";
import { useToast } from "@/components/ui/Toast";
import Button from "@/components/ui/Button";

const THEME_OPTIONS: { value: Theme; title: string; description: string }[] = [
  {
    value: "system",
    title: "System",
    description: "Automatically match your device OS preference",
  },
  {
    value: "light",
    title: "Light",
    description: "Bright, crisp interface for well-lit environments",
  },
  {
    value: "dark",
    title: "Dark",
    description: "Low-glare dark interface for comfortable night study",
  },
];

export default function SettingsPage() {
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const { addToast } = useToast();

  async function handleSelectTheme(next: Theme) {
    setTheme(next);
    try {
      await updateStudentProfile({ theme_preference: next });
      addToast("success", `Theme set to ${next}`);
    } catch {
      // Theme is already persisted locally even if profile isn't created yet
    }
  }

  return (
    <>
      <Header title="Settings" />
      <div className="px-4 md:px-6 py-6 md:py-8 max-w-3xl mx-auto space-y-8 animate-fade-in">
        <section>
          <h2 className="text-lg font-semibold text-surface-900 dark:text-white mb-4">
            Appearance
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {THEME_OPTIONS.map((opt) => {
              const selected = theme === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => handleSelectTheme(opt.value)}
                  className={`p-4 rounded-2xl border-2 text-left transition-all cursor-pointer ${
                    selected
                      ? "border-primary-500 bg-primary-50 dark:bg-primary-950/60"
                      : "border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 hover:border-surface-300 dark:hover:border-surface-700"
                  }`}
                >
                  <p className="font-semibold text-surface-900 dark:text-white mb-1">
                    {opt.title}
                  </p>
                  <p className="text-xs text-surface-500 dark:text-surface-400">
                    {opt.description}
                  </p>
                </button>
              );
            })}
          </div>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-surface-900 dark:text-white mb-4">
            Account
          </h2>
          <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 p-6 space-y-4">
            <div>
              <p className="text-xs text-surface-500 dark:text-surface-400">Name</p>
              <p className="text-sm font-medium text-surface-900 dark:text-white mt-0.5">
                {user?.name || "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-surface-500 dark:text-surface-400">Email</p>
              <p className="text-sm font-medium text-surface-900 dark:text-white mt-0.5">
                {user?.email || "—"}
              </p>
            </div>
          </div>
        </section>

        <section>
          <h2 className="text-lg font-semibold text-danger-600 dark:text-danger-400 mb-4">
            Session
          </h2>
          <div className="rounded-2xl border border-danger-200 dark:border-danger-600/40 bg-danger-50/50 dark:bg-danger-950/30 p-6 flex items-center justify-between gap-4">
            <div>
              <p className="text-sm font-medium text-surface-900 dark:text-white">
                Sign Out
              </p>
              <p className="text-xs text-surface-500 dark:text-surface-400">
                Revoke your current session token on this device
              </p>
            </div>
            <Button variant="danger" size="sm" onClick={() => logout()}>
              Sign Out
            </Button>
          </div>
        </section>
      </div>
    </>
  );
}
