import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";
import { proxy } from "./proxy";

function request(path: string, cookie?: string) {
  return new NextRequest(`http://localhost:3000${path}`, { headers: cookie ? { cookie } : {} });
}

describe("proxy", () => {
  it("a signed-out request to any page is sent to /login", () => {
    for (const path of ["/", "/jobs"]) {
      expect(proxy(request(path)).headers.get("location")).toBe("http://localhost:3000/login");
    }
  });

  it("/login, /api/auth/* and /api/daily pass when signed out", () => {
    for (const path of ["/login", "/api/auth/sign-in/email", "/api/daily"]) {
      expect(proxy(request(path)).headers.get("location")).toBeNull();
    }
  });

  it("a request with a session cookie passes", () => {
    expect(proxy(request("/", "better-auth.session_token=abc.def")).headers.get("location")).toBeNull();
  });
});
