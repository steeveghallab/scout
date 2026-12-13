import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { POST } from "./route";

const SETTINGS = {
  CRON_SECRET: "a-secret-of-16-chars",
  GITHUB_DISPATCH_TOKEN: "github_pat_test",
  DAILY_PROFILE: "SG_test",
  DAILY_DATABASE: "test",
};

function call(authorization?: string) {
  return POST(new Request("http://localhost:3000/api/daily", {
    method: "POST",
    headers: authorization ? { authorization } : {},
  }));
}

describe("POST /api/daily", () => {
  let github: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    for (const [name, value] of Object.entries(SETTINGS)) vi.stubEnv(name, value);
    github = vi.fn(async () => Response.json({ workflow_run_id: 1 }));
    vi.stubGlobal("fetch", github);
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("a call without the right secret gets 401 and sends nothing", async () => {
    for (const authorization of [undefined, "Bearer wrong"]) {
      expect((await call(authorization)).status).toBe(401);
    }
    expect(github).not.toHaveBeenCalled();
  });

  it("a call with the secret sends one dispatch of daily.yml on main with the settings' profile and test database", async () => {
    expect((await call(`Bearer ${SETTINGS.CRON_SECRET}`)).status).toBe(200);
    expect(github).toHaveBeenCalledOnce();
    const [url, init] = github.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("https://api.github.com/repos/steeveghallab/scout/actions/workflows/daily.yml/dispatches");
    expect(init.method).toBe("POST");
    expect(new Headers(init.headers).get("authorization")).toBe("Bearer github_pat_test");
    expect(JSON.parse(init.body as string)).toEqual({ ref: "main", inputs: { profile: "SG_test", database: "test" } });
  });

  it("a call with the secret into the prod database sends its dispatch on release", async () => {
    vi.stubEnv("DAILY_DATABASE", "prod");
    expect((await call(`Bearer ${SETTINGS.CRON_SECRET}`)).status).toBe(200);
    const [, init] = github.mock.calls[0] as [string, RequestInit];
    expect(JSON.parse(init.body as string)).toEqual({ ref: "release", inputs: { profile: "SG_test", database: "prod" } });
  });

  it("a GitHub refusal answers an error with GitHub's status", async () => {
    github.mockResolvedValueOnce(new Response("Bad credentials", { status: 401 }));
    const response = await call(`Bearer ${SETTINGS.CRON_SECRET}`);
    expect(response.status).toBe(502);
    expect(await response.text()).toContain("GitHub answered 401");
  });

  it("a missing setting answers an error naming it", async () => {
    vi.stubEnv("DAILY_PROFILE", "");
    const response = await call(`Bearer ${SETTINGS.CRON_SECRET}`);
    expect(response.status).toBe(500);
    expect(await response.text()).toContain("DAILY_PROFILE");
    expect(github).not.toHaveBeenCalled();
  });
});
