"use client";

/* ============================================
   EduMentorAI — Reset Password Page (Golden + Black Luxury)
   ============================================ */

import { Suspense, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useToast } from "@/components/ui/Toast";
import { ApiRequestError } from "@/lib/api/client";
import * as authApi from "@/lib/api/auth";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import LoadingSpinner from "@/components/ui/LoadingSpinner";

function ResetPasswordForm() {
  const { addToast } = useToast();
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get("token");

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [errors, setErrors] = useState<{
    password?: string;
    confirmPassword?: string;
    general?: string;
  }>({});

  function validate(): boolean {
    const next: typeof errors = {};
    if (!password) next.password = "Password is required";
    else if (password.length < 8) next.password = "Password must be at least 8 characters";
    else if (!/(?=.*[a-z])(?=.*[A-Z])(?=.*\d)/.test(password))
      next.password = "Password must contain uppercase, lowercase, and a number";

    if (!confirmPassword) next.confirmPassword = "Please confirm your password";
    else if (password !== confirmPassword) next.confirmPassword = "Passwords do not match";

    setErrors(next);
    return Object.keys(next).length === 0;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!validate() || !token) return;

    setIsLoading(true);
    setErrors({});
    try {
      await authApi.resetPassword({
        token,
        password,
        confirm_password: confirmPassword,
      });
      addToast("success", "Password reset successfully! Please sign in.");
      router.push("/login");
    } catch (error) {
      if (error instanceof ApiRequestError) {
        setErrors({
          general:
            error.statusCode === 400 || error.statusCode === 401
              ? "Invalid or expired reset link. Please request a new one."
              : error.message,
        });
      } else {
        setErrors({ general: "Unable to connect. Please try again." });
      }
    } finally {
      setIsLoading(false);
    }
  }

  if (!token) {
    return (
      <>
        <h1 className="font-serif text-3xl font-semibold text-surface-900 dark:text-white tracking-tight mb-1.5">
          Reset Password
        </h1>
        <p className="text-sm text-surface-500 dark:text-slate-400 mb-6">
          This reset link is missing or incomplete
        </p>
        <div className="p-4 rounded-2xl bg-danger-50 dark:bg-danger-950/50 border border-danger-200 dark:border-danger-500/35 text-sm text-danger-600 dark:text-danger-300">
          Please request a new password reset email to continue.
        </div>
        <Button
          variant="primary"
          fullWidth
          size="lg"
          className="shimmer-btn rounded-full mt-5"
          onClick={() => router.push("/forgot-password")}
        >
          Request New Link
        </Button>
        <p className="mt-6 text-center text-sm text-surface-500 dark:text-slate-400">
          <Link href="/login" className="font-semibold text-[#9c7a16] dark:text-[#f3d678] hover:underline">
            Back to Sign In
          </Link>
        </p>
      </>
    );
  }

  return (
    <>
      <div className="mb-7">
        <h1 className="font-serif text-3xl font-semibold text-surface-900 dark:text-white tracking-tight">
          Create New Password
        </h1>
        <p className="text-sm text-surface-500 dark:text-slate-400 mt-1.5">
          Enter a strong new password for your account
        </p>
      </div>

      {errors.general && (
        <div
          className="mb-5 p-3.5 rounded-xl bg-danger-50 dark:bg-danger-950/50 border border-danger-200 dark:border-danger-500/35 text-sm text-danger-600 dark:text-danger-300"
          role="alert"
        >
          {errors.general}
        </div>
      )}

      <form method="post" onSubmit={handleSubmit} className="space-y-4" noValidate>
        <Input
          id="reset-password"
          label="New Password"
          type="password"
          placeholder="Create a strong password"
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={errors.password}
          helperText={
            !errors.password
              ? "At least 8 characters with uppercase, lowercase, and number"
              : undefined
          }
          disabled={isLoading}
        />
        <Input
          id="reset-confirm-password"
          label="Confirm Password"
          type="password"
          placeholder="Repeat your password"
          autoComplete="new-password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          error={errors.confirmPassword}
          disabled={isLoading}
        />
        <Button
          type="submit"
          fullWidth
          size="lg"
          isLoading={isLoading}
          className="shimmer-btn rounded-full mt-1"
        >
          Reset Password
        </Button>
      </form>

      <div className="mt-7 pt-5 border-t border-surface-200 dark:border-white/[0.08] text-center text-sm text-surface-500 dark:text-slate-400">
        <Link href="/login" className="font-semibold text-[#9c7a16] dark:text-[#f3d678] hover:underline">
          Back to Sign In
        </Link>
      </div>
    </>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<LoadingSpinner size="md" label="Loading…" />}>
      <ResetPasswordForm />
    </Suspense>
  );
}
