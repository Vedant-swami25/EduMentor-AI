"use client";

/* ============================================
   EduMentorAI — Forgot Password Page
   Student-friendly flow — never exposes internal delivery codes or raw tokens.
   ============================================ */

import { Suspense, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useToast } from "@/components/ui/Toast";
import { ApiRequestError } from "@/lib/api/client";
import * as authApi from "@/lib/api/auth";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import LoadingSpinner from "@/components/ui/LoadingSpinner";

function ForgotPasswordForm() {
  const { addToast } = useToast();
  const router = useRouter();

  const [email, setEmail] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | undefined>(undefined);
  const [submittedMessage, setSubmittedMessage] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFieldError(undefined);

    if (!email.trim()) {
      setFieldError("Email is required");
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setFieldError("Enter a valid email");
      return;
    }

    setIsLoading(true);
    try {
      const response = await authApi.forgotPassword({ email: email.trim() });
      setSubmittedMessage(response.message);
      addToast("info", "If your email is registered, we'll process your reset request.");
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setError(err.message);
      } else {
        setError("Unable to connect right now. Please try again.");
      }
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <>
      <h1 className="font-serif text-3xl font-semibold text-surface-900 dark:text-white tracking-tight mb-1.5">
        Forgot password?
      </h1>
      <p className="text-sm text-surface-500 dark:text-slate-400 mb-7">
        Enter your email address to reset your password
      </p>

      {error && (
        <div
          className="mb-4 p-3 rounded-xl bg-danger-50 dark:bg-danger-950/60 border border-danger-200 dark:border-danger-600/40 text-sm text-danger-600 dark:text-danger-400"
          role="alert"
        >
          {error}
        </div>
      )}

      {!submittedMessage ? (
        <form method="post" onSubmit={handleSubmit} className="space-y-4" noValidate>
          <Input
            id="forgot-email"
            label="Email"
            type="email"
            placeholder="you@example.com"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            error={fieldError}
            disabled={isLoading}
          />
          <Button
            type="submit"
            fullWidth
            size="lg"
            isLoading={isLoading}
            className="shimmer-btn !text-[#0a0e14] !border-0 font-semibold rounded-full"
          >
            Send Reset Instructions
          </Button>
        </form>
      ) : (
        <div className="space-y-4">
          <div className="p-4 rounded-2xl bg-amber-50 dark:bg-[#d4af37]/10 border border-[#d4af37]/30 text-sm text-surface-800 dark:text-slate-200">
            <p className="font-semibold mb-1">Check your inbox</p>
            <p>{submittedMessage}</p>
          </div>
          <Button variant="outline" fullWidth onClick={() => router.push("/login")}>
            Back to Sign In
          </Button>
        </div>
      )}

      <p className="mt-6 text-center text-sm text-surface-500 dark:text-slate-400">
        Remember your password?{" "}
        <Link
          href="/login"
          className="font-semibold text-[#b8921f] dark:text-[#d4af37] hover:underline"
        >
          Sign in
        </Link>
      </p>
    </>
  );
}

export default function ForgotPasswordPage() {
  return (
    <Suspense fallback={<LoadingSpinner size="md" label="Loading…" />}>
      <ForgotPasswordForm />
    </Suspense>
  );
}
