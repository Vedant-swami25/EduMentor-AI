"use client";

/* ============================================
   EduMentorAI — Register Page (Golden + Black Luxury)
   ============================================ */

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useAuth } from "@/lib/auth/context";
import { useToast } from "@/components/ui/Toast";
import { ApiRequestError } from "@/lib/api/client";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";

const registerSchema = z
  .object({
    name: z.string().min(2, "Name must be at least 2 characters"),
    email: z.string().email("Enter a valid email"),
    password: z
      .string()
      .min(8, "Password must be at least 8 characters")
      .regex(/[a-z]/, "Password must contain a lowercase letter")
      .regex(/[A-Z]/, "Password must contain an uppercase letter")
      .regex(/\d/, "Password must contain a number"),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

type RegisterFormData = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const { register: registerUser } = useAuth();
  const { addToast } = useToast();
  const router = useRouter();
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
  } = useForm<RegisterFormData>({
    resolver: zodResolver(registerSchema),
    defaultValues: { name: "", email: "", password: "", confirmPassword: "" },
  });

  async function onSubmit(data: RegisterFormData) {
    setIsLoading(true);
    setGeneralError(null);

    try {
      await registerUser({
        name: data.name.trim(),
        email: data.email.trim(),
        password: data.password,
        confirm_password: data.confirmPassword,
      });
      addToast("success", "Account created! Let's set up your profile.");
      router.push("/onboarding");
    } catch (error) {
      if (error instanceof ApiRequestError) {
        setGeneralError(
          error.statusCode === 409
            ? "An account with this email already exists."
            : error.message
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
          Create your account
        </h1>
        <p className="text-sm text-surface-500 dark:text-slate-400 mt-1.5">
          Begin your personalized learning experience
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

      <form method="post" onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        <Input
          id="register-name"
          label="Full Name"
          type="text"
          placeholder="Your name"
          autoComplete="name"
          {...register("name")}
          error={errors.name?.message}
          disabled={isLoading}
        />
        <Input
          id="register-email"
          label="Email"
          type="email"
          placeholder="you@example.com"
          autoComplete="email"
          {...register("email")}
          error={errors.email?.message}
          disabled={isLoading}
        />
        <Input
          id="register-password"
          label="Password"
          type="password"
          placeholder="Create a strong password"
          autoComplete="new-password"
          {...register("password")}
          error={errors.password?.message}
          helperText={
            !errors.password
              ? "At least 8 characters with uppercase, lowercase, and number"
              : undefined
          }
          disabled={isLoading}
        />
        <Input
          id="register-confirm-password"
          label="Confirm Password"
          type="password"
          placeholder="Repeat your password"
          autoComplete="new-password"
          {...register("confirmPassword")}
          error={errors.confirmPassword?.message}
          disabled={isLoading}
        />

        <Button
          type="submit"
          fullWidth
          size="lg"
          isLoading={isLoading}
          disabled={!hydrated || isLoading}
          className="shimmer-btn rounded-full mt-2"
        >
          Create Account
        </Button>
      </form>

      <div className="mt-7 pt-5 border-t border-surface-200 dark:border-white/[0.08] text-center text-sm text-surface-500 dark:text-slate-400">
        Already have an account?{" "}
        <Link
          href="/login"
          className="font-semibold text-[#9c7a16] dark:text-[#f3d678] hover:underline"
        >
          Sign in
        </Link>
      </div>
    </>
  );
}
