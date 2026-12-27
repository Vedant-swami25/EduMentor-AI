"use client";

/* ============================================
   EduMentorAI — Forgot Password Page
   Honest dev-only reset-token workflow (no fake email claim)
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
  const [deliveryMode, setDeliveryMode] = useState<string | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);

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
      setDeliveryMode(response.delivery_mode);
      setDevToken(response.reset_token || null);
      addToast("info", "Reset request processed.");
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setError(err.message);
      } else {
        setError("Unable to connect. Please check your connection and try again.");
      }
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <>
      <h1 className="text-2xl font-bold text-surface-900 dark:text-white mb-1">
        Forgot password?
      </h1>
      <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
        Generate a secure reset token to set a new password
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
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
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
          <Button type="submit" fullWidth size="lg" isLoading={isLoading}>
            Request Reset Token
          </Button>
        </form>
      ) : (
        <div className="space-y-4">
          <div className="p-4 rounded-xl bg-primary-50 dark:bg-primary-950/60 border border-primary-200 dark:border-primary-800 text-sm text-primary-800 dark:text-primary-200">
            <p className="font-semibold mb-1">Request processed</p>
            <p>{submittedMessage}</p>
            {deliveryMode && (
              <p className="text-xs mt-2 opacity-80">
                Delivery mode: <code>{deliveryMode}</code>
              </p>
            )}
          </div>

          {devToken && (
            <div className="p-4 rounded-xl bg-warning-50 dark:bg-warning-950/60 border border-warning-400 text-sm">
              <p className="font-semibold text-warning-700 dark:text-warning-400 mb-1">
                Development-Only Reset Token
              </p>
              <p className="text-xs text-warning-700 dark:text-warning-300 mb-2">
                No email was sent. Use the button below to continue resetting your password locally.
              </p>
              <code className="block p-2 text-xs bg-white dark:bg-surface-900 rounded break-all border border-warning-200 dark:border-warning-700">
                {devToken}
              </code>
              <Button
                variant="primary"
                fullWidth
                className="mt-3"
                onClick={() =>
                  router.push(`/reset-password?token=${encodeURIComponent(devToken)}`)
                }
              >
                Continue to Reset Password
              </Button>
            </div>
          )}

          <Button variant="outline" fullWidth onClick={() => router.push("/login")}>
            Back to Sign In
          </Button>
        </div>
      )}

      <p className="mt-6 text-center text-sm text-surface-500 dark:text-surface-400">
        Remember your password?{" "}
        <Link
          href="/login"
          className="font-semibold text-primary-600 dark:text-primary-400 hover:underline"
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
