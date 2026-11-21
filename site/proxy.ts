// Signed out, every page sends to /login. A quick check of the session cookie only: each page checks
// the session itself (Next.js docs: Proxy is an optimistic check, not the authorization).
import { getSessionCookie } from "better-auth/cookies";
import { NextResponse, type NextRequest } from "next/server";

const OPEN = ["/login", "/api/auth/"];

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  if (OPEN.some((path) => pathname === path || pathname.startsWith(path)) || getSessionCookie(request)) {
    return NextResponse.next();
  }
  return NextResponse.redirect(new URL("/login", request.url));
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
