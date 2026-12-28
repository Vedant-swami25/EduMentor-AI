"use client";

import { useEffect, useState } from "react";
import Header from "@/components/dashboard/Header";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { useToast } from "@/components/ui/Toast";
import { changePassword, deleteAccount, exportAccountData } from "@/lib/api/auth";
import { getStudentProfile, updateStudentProfile } from "@/lib/api/learner";
import { useAuth } from "@/lib/auth/context";
import { useTheme, type Theme } from "@/lib/auth/ThemeProvider";

const THEME_OPTIONS: { value: Theme; title: string; description: string }[] = [
  {
    value: "system",
    title: "System",
    description: "Automatically match your device preference",
  },
  {
    value: "light",
    title: "Light",
    description: "Bright, crisp interface for daytime study",
  },
  {
    value: "dark",
    title: "Dark",
    description: "Deep dark interface for comfortable night study",
  },
];

const LANG_OPTIONS = [
  { value: "en", label: "English" },
  { value: "hi", label: "Hindi" },
  { value: "hinglish", label: "Hinglish" },
];

export default function SettingsPage() {
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const { addToast } = useToast();

  const [preferredLanguage, setPreferredLanguage] = useState("en");
  const [savingLang, setSavingLang] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [changingPwd, setChangingPwd] = useState(false);

  const [exporting, setExporting] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [deletePwd, setDeletePwd] = useState("");
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    let active = true;
    getStudentProfile()
      .then((p) => {
        if (active && p.preferred_language) {
          setPreferredLanguage(p.preferred_language);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  async function handleSelectTheme(next: Theme) {
    setTheme(next);
    try {
      await updateStudentProfile({ theme_preference: next });
      addToast("success", `Theme set to ${next}.`);
    } catch {
      // Theme persists locally even if profile isn't created yet
    }
  }

  async function handleSelectLanguage(next: string) {
    setPreferredLanguage(next);
    setSavingLang(true);
    try {
      await updateStudentProfile({ preferred_language: next });
      addToast("success", "Default teaching language saved.");
    } catch {
      addToast("error", "Complete your profile setup first to save language preferences.");
    } finally {
      setSavingLang(false);
    }
  }

  async function handleChangePassword(e: React.FormEvent) {
    e.preventDefault();
    if (!currentPassword || !newPassword || !confirmPassword) {
      addToast("error", "Please fill in all password fields.");
      return;
    }
    if (newPassword !== confirmPassword) {
      addToast("error", "New passwords do not match.");
      return;
    }
    setChangingPwd(true);
    try {
      await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      addToast("success", "Password updated successfully.");
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Could not update password.");
    } finally {
      setChangingPwd(false);
    }
  }

  async function handleExportData() {
    setExporting(true);
    try {
      const payload = await exportAccountData();
      const blob = new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "edumentorai-my-data.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      addToast("success", "Your learning data export has been downloaded.");
    } catch {
      addToast("error", "Could not export your data right now. Please try again.");
    } finally {
      setExporting(false);
    }
  }

  async function handleDeleteAccount() {
    if (!deletePwd) {
      addToast("error", "Please enter your password to confirm deletion.");
      return;
    }
    setDeleting(true);
    try {
      await deleteAccount(deletePwd);
      setShowDeleteModal(false);
      await logout();
    } catch (err) {
      addToast("error", err instanceof Error ? err.message : "Could not delete account.");
    } finally {
      setDeleting(false);
    }
  }

  return (
    <>
      <Header title="Settings" />
      <div className="px-4 md:px-8 py-6 md:py-8 max-w-3xl mx-auto space-y-8 stagger-in">
        {/* Appearance */}
        <section className="rounded-3xl glass-luxury p-6 space-y-4">
          <h2 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
            Appearance
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {THEME_OPTIONS.map((opt) => {
              const selected = theme === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => void handleSelectTheme(opt.value)}
                  className={`p-4 rounded-2xl border-2 text-left transition-all cursor-pointer ${
                    selected
                      ? "border-[#d4af37] bg-amber-50/70 dark:bg-[#d4af37]/10"
                      : "border-surface-200 dark:border-white/10 hover:border-[#d4af37]/40"
                  }`}
                >
                  <p className="font-semibold text-surface-900 dark:text-white mb-1">
                    {opt.title}
                  </p>
                  <p className="text-xs text-surface-500 dark:text-slate-400">
                    {opt.description}
                  </p>
                </button>
              );
            })}
          </div>
        </section>

        {/* Learning Preferences */}
        <section className="rounded-3xl glass-luxury p-6 space-y-4">
          <h2 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
            Default Teaching Language
          </h2>
          <div className="flex flex-wrap gap-2.5">
            {LANG_OPTIONS.map((lang) => (
              <button
                key={lang.value}
                type="button"
                disabled={savingLang}
                onClick={() => void handleSelectLanguage(lang.value)}
                className={`px-5 py-2 rounded-full text-sm font-semibold border cursor-pointer transition-all ${
                  preferredLanguage === lang.value
                    ? "gold-gradient text-[#0a0e14] border-transparent"
                    : "border-surface-300 dark:border-white/10 text-surface-700 dark:text-slate-300 hover:border-[#d4af37]/40"
                }`}
              >
                {lang.label}
              </button>
            ))}
          </div>
        </section>

        {/* Account Security — Change Password */}
        <section className="rounded-3xl glass-luxury p-6 space-y-4">
          <h2 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
            Account Security
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pb-4 border-b border-surface-200 dark:border-white/[0.08]">
            <div>
              <p className="text-xs text-surface-500 dark:text-slate-400">Name</p>
              <p className="text-sm font-medium text-surface-900 dark:text-white mt-0.5">
                {user?.name || "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-surface-500 dark:text-slate-400">Email</p>
              <p className="text-sm font-medium text-surface-900 dark:text-white mt-0.5">
                {user?.email || "—"}
              </p>
            </div>
          </div>

          <form onSubmit={(e) => void handleChangePassword(e)} className="space-y-3">
            <p className="text-sm font-semibold text-surface-900 dark:text-white">
              Change Password
            </p>
            <Input
              id="current-password"
              type="password"
              label="Current Password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
            />
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Input
                id="new-password"
                type="password"
                label="New Password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
              <Input
                id="confirm-new-password"
                type="password"
                label="Confirm New Password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
              />
            </div>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={changingPwd}
              className="gold-gradient !text-[#0a0e14] !border-0 font-semibold rounded-full px-5"
            >
              Update Password
            </Button>
          </form>
        </section>

        {/* Data Export & Session */}
        <section className="rounded-3xl glass-luxury p-6 space-y-4">
          <h2 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
            Your Data &amp; Session
          </h2>
          <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-surface-200 dark:border-white/[0.08]">
            <div>
              <p className="text-sm font-medium text-surface-900 dark:text-white">
                Download My Data
              </p>
              <p className="text-xs text-surface-500 dark:text-slate-400">
                Export your profile, lessons, documents list, and activity history.
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              isLoading={exporting}
              onClick={() => void handleExportData()}
            >
              Export Data
            </Button>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-sm font-medium text-surface-900 dark:text-white">Sign Out</p>
              <p className="text-xs text-surface-500 dark:text-slate-400">
                End your session on this device.
              </p>
            </div>
            <Button variant="secondary" size="sm" onClick={() => void logout()}>
              Sign Out
            </Button>
          </div>
        </section>

        {/* Delete Account */}
        <section className="rounded-3xl border border-danger-200 dark:border-danger-600/40 bg-danger-50/40 dark:bg-danger-950/20 p-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-sm font-semibold text-danger-700 dark:text-danger-400">
              Delete Account
            </p>
            <p className="text-xs text-surface-600 dark:text-slate-400">
              Permanently remove your account and saved learning records.
            </p>
          </div>
          <Button variant="danger" size="sm" onClick={() => setShowDeleteModal(true)}>
            Delete Account
          </Button>
        </section>
      </div>

      {showDeleteModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-3xl bg-white dark:bg-[#101622] border border-surface-200 dark:border-white/10 p-6 space-y-4 shadow-2xl">
            <h3 className="font-serif text-xl font-semibold text-surface-900 dark:text-white">
              Confirm Account Deletion
            </h3>
            <p className="text-sm text-surface-600 dark:text-slate-300">
              Enter your password to permanently delete your account. This action cannot be undone.
            </p>
            <Input
              id="delete-confirm-password"
              type="password"
              label="Password"
              value={deletePwd}
              onChange={(e) => setDeletePwd(e.target.value)}
            />
            <div className="flex justify-end gap-2.5">
              <Button variant="ghost" onClick={() => setShowDeleteModal(false)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                isLoading={deleting}
                onClick={() => void handleDeleteAccount()}
              >
                Delete Permanently
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
