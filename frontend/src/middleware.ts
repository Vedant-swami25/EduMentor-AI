/* ============================================
   EduMentorAI — Next.js Middleware
   Public landing/auth routes + protected app routes
   ============================================ */

import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const AUTH_ONLY_PUBLIC_ROUTES = ["/login", "/register"];

const PROTECTED_ROUTES = [
  "/dashboard",
  "/learn",
  "/documents",
  "/teaching-room",
  "/mastery",
  "/assessment",
  "/roadmap",
  "/progress",
  "/profile",
  "/settings",
  "/onboarding",
];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const sessionCookie = request.cookies.get("edumentor_session")?.value;

  const isAuthOnlyPublic = AUTH_ONLY_PUBLIC_ROUTES.some(
    (route) => pathname === route || pathname.startsWith(route + "/")
  );
  const isProtectedRoute = PROTECTED_ROUTES.some(
    (route) => pathname === route || pathname.startsWith(route + "/")
  );

  // Unauthenticated access to protected route -> redirect to login
  if (!sessionCookie && isProtectedRoute) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("redirect", pathname);
    return NextResponse.redirect(loginUrl);
  }

  // Already signed in visiting login/register -> redirect to dashboard
  if (sessionCookie && isAuthOnlyPublic) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|api|.*\\..*$).*)"],
};
