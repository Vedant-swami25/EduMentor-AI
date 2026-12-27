"use client";

/* ============================================
   EduMentorAI — Login Page
   ============================================ */

import { Suspense, useState } from "react";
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

      if (redirectTo) {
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
          error.statusCode === 401 ? "Invalid email or password" : error.message
        );
      } else {
        setGeneralError("Unable to connect. Please check your connection and try again.");
      }
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <>
      <h1 className="text-2xl font-bold text-surface-900 dark:text-white mb-1">
        Welcome back
      </h1>
      <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
        Sign in to continue learning
      </p>

      {generalError && (
        <div
          className="mb-4 p-3 rounded-xl bg-danger-50 dark:bg-danger-950/60 border border-danger-200 dark:border-danger-600/40 text-sm text-danger-600 dark:text-danger-400"
          role="alert"
        >
          {generalError}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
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

        <div className="flex justify-end">
          <Link
            href="/forgot-password"
            className="text-xs font-medium text-primary-600 dark:text-primary-400 hover:underline"
          >
            Forgot password?
          </Link>
        </div>

        <Button type="submit" fullWidth size="lg" isLoading={isLoading}>
          Sign In
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-surface-500 dark:text-surface-400">
        Don&apos;t have an account?{" "}
        <Link
          href="/register"
          className="font-semibold text-primary-600 dark:text-primary-400 hover:underline"
        >
          Create one
        </Link>
      </p>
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
