"use client";

/* ============================================
   EduMentorAI — Login Page (Golden + Black Luxury)
   Defense-in-depth: method="post" + hydrated guard prevents
   credentials from EVER submitting as a native GET query string.
   ============================================ */

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useAuth } from "@/lib/auth/context";
import { useToast } from "@/components/ui/Toast";
import { ApiRequestError } from "@/lib/api/client";
import { getOnboardingStatus } from "@/lib/api/learner";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import LoadingSpinner from "@/components/ui/LoadingSpinner";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Password is required"),
});

type LoginFormData = z.infer<typeof loginSchema>;

function LoginForm() {
  const { login } = useAuth();
  const { addToast } = useToast();
  const router = useRouter();
  const searchParams = useSearchParams();
  const redirectTo = searchParams.get("redirect");

  const [isLoading, setIsLoading] = useState(false);
  const [generalError, setGeneralError] = useState<string | null>(null);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    const id = requestAnimationFrame(() => setHydrated(true));
    return () => cancelAnimationFrame(id);
  }, []);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginFormData>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  async function onSubmit(data: LoginFormData) {
    setIsLoading(true);
    setGeneralError(null);

    try {
      await login({ email: data.email.trim(), password: data.password });
      addToast("success", "Welcome back!");

      if (redirectTo && redirectTo.startsWith("/") && !redirectTo.startsWith("//")) {
        router.push(redirectTo);
        return;
      }

      try {
        const status = await getOnboardingStatus();
        router.push(status.onboarding_completed ? "/dashboard" : "/onboarding");
      } catch {
        router.push("/dashboard");
      }
    } catch (error) {
      if (error instanceof ApiRequestError) {
        setGeneralError(
          error.statusCode === 401 ? "Invalid email or password." : error.message
        );
      } else {
        setGeneralError("Unable to reach the server. Please check your connection and try again.");
      }
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <>
      <div className="mb-7">
        <h1 className="font-serif text-3xl font-semibold text-surface-900 dark:text-white tracking-tight">
          Welcome back
        </h1>
        <p className="text-sm text-surface-500 dark:text-slate-400 mt-1.5">
          Sign in to continue your personalized learning journey
        </p>
      </div>

      {generalError && (
        <div
          className="mb-5 p-3.5 rounded-xl bg-danger-50 dark:bg-danger-950/50 border border-danger-200 dark:border-danger-500/35 text-sm text-danger-600 dark:text-danger-300"
          role="alert"
        >
          {generalError}
        </div>
      )}

      <form
        method="post"
        onSubmit={handleSubmit(onSubmit)}
        className="space-y-4"
        noValidate
      >
        <Input
          id="login-email"
          label="Email"
          type="email"
          placeholder="you@example.com"
          autoComplete="email"
          {...register("email")}
          error={errors.email?.message}
          disabled={isLoading}
        />
        <Input
          id="login-password"
          label="Password"
          type="password"
          placeholder="Enter your password"
          autoComplete="current-password"
          {...register("password")}
          error={errors.password?.message}
          disabled={isLoading}
        />

        <div className="flex justify-end pt-0.5">
          <Link
            href="/forgot-password"
            className="text-xs font-medium text-[#9c7a16] dark:text-[#d4af37] hover:underline"
          >
            Forgot password?
          </Link>
        </div>

        <Button
          type="submit"
          fullWidth
          size="lg"
          isLoading={isLoading}
          disabled={!hydrated || isLoading}
          className="shimmer-btn rounded-full mt-1"
        >
          Sign In
        </Button>
      </form>

      <div className="mt-7 pt-5 border-t border-surface-200 dark:border-white/[0.08] text-center text-sm text-surface-500 dark:text-slate-400">
        Don&apos;t have an account?{" "}
        <Link
          href="/register"
          className="font-semibold text-[#9c7a16] dark:text-[#f3d678] hover:underline"
        >
          Create one
        </Link>
      </div>
    </>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<LoadingSpinner size="md" label="Loading…" />}>
      <LoginForm />
    </Suspense>
  );
}
