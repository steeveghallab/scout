import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { dispatch, runOf, startRun } from "./github";

const RUNS = "https://api.github.com/repos/steeveghallab/scout/actions/workflows/daily.yml/runs";
const DISPATCH = "https://api.github.com/repos/steeveghallab/scout/actions/workflows/daily.yml/dispatches";

function run(id: number, title: string, status: string, conclusion: string | null = null) {
  return { id, display_title: title, status, conclusion, run_started_at: "2026-12-03T13:05:00Z", created_at: "2026-12-03T13:04:00Z" };
}

describe("GitHub runs of daily.yml", () => {
  let github: ReturnType<typeof vi.fn>;
  let runs: ReturnType<typeof run>[];

  beforeEach(() => {
    vi.stubEnv("GITHUB_DISPATCH_TOKEN", "github_pat_test");
    vi.stubEnv("DAILY_DATABASE", "test");
    runs = [];
    github = vi.fn(async (url: string) => {
      if (url === DISPATCH) return Response.json({ workflow_run_id: 42 });
      if (url.startsWith(`${RUNS}?`)) return Response.json({ workflow_runs: runs });
      const one = runs.find((r) => url.endsWith(`/actions/runs/${r.id}`));
      return one ? Response.json(one) : new Response("Not Found", { status: 404 });
    });
    vi.stubGlobal("fetch", github);
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  const dispatches = () => github.mock.calls.filter(([url]) => url === DISPATCH);

  it("a start into test sends one dispatch of daily.yml on main with the profile and the settings' database", async () => {
    runs = [run(7, "Daily fetch SG_test test", "completed", "success")];
    const started = await startRun(["SG", "SG_test"], "SG_test");
    expect(started).toMatchObject({ id: 42, going: true });
    expect(dispatches()).toHaveLength(1);
    const [, init] = dispatches()[0] as [string, RequestInit];
    expect(init.method).toBe("POST");
    expect(new Headers(init.headers).get("authorization")).toBe("Bearer github_pat_test");
    expect(JSON.parse(init.body as string)).toEqual({ ref: "main", inputs: { profile: "SG_test", database: "test" } });
  });

  it("a start into prod sends one dispatch of daily.yml on release", async () => {
    vi.stubEnv("DAILY_DATABASE", "prod");
    await startRun(["SG"], "SG");
    expect(dispatches()).toHaveLength(1);
    const [, init] = dispatches()[0] as [string, RequestInit];
    expect(JSON.parse(init.body as string)).toEqual({ ref: "release", inputs: { profile: "SG", database: "prod" } });
  });

  it("the newest run is read on the branch of the settings' database", async () => {
    const branches = () => github.mock.calls.map(([url]) => url as string).filter((url) => url.startsWith(`${RUNS}?`))
      .map((url) => new URL(url).searchParams.get("branch"));
    await runOf(["SG_test"], "SG_test");
    vi.stubEnv("DAILY_DATABASE", "prod");
    await runOf(["SG_test"], "SG_test");
    expect(branches()).toEqual(["main", "release"]);
  });

  it("a profile outside the login's profiles sends nothing", async () => {
    await expect(startRun(["SG"], "SG_test")).rejects.toThrow("SG_test");
    await expect(runOf(["SG"], "SG_test")).rejects.toThrow("SG_test");
    expect(github).not.toHaveBeenCalled();
  });

  it("a going run of the profile refuses the start and sends nothing", async () => {
    for (const status of ["queued", "in_progress", "pending"]) {
      runs = [run(8, "Daily fetch SG test", "completed", "success"), run(9, "Daily fetch SG_test test", status)];
      expect(await startRun(["SG_test"], "SG_test")).toBe("going");
    }
    expect(dispatches()).toHaveLength(0);
  });

  it("a GitHub refusal throws an error with GitHub's status", async () => {
    github.mockResolvedValueOnce(new Response("Bad credentials", { status: 401 }));
    await expect(dispatch("SG_test", "test")).rejects.toThrow("GitHub answered 401");
  });

  it("a missing setting throws an error naming it", async () => {
    vi.stubEnv("GITHUB_DISPATCH_TOKEN", "");
    await expect(runOf(["SG_test"], "SG_test")).rejects.toThrow("GITHUB_DISPATCH_TOKEN");
    expect(github).not.toHaveBeenCalled();
  });

  it("the profile's newest run: going, finished or failed; none when it has no run", async () => {
    expect(await runOf(["SG_test"], "SG_test")).toBeNull();
    runs = [run(9, "Daily fetch SG_test prod", "in_progress"), run(5, "Daily fetch SG_test test", "in_progress")];
    expect(await runOf(["SG_test"], "SG_test")).toEqual({ id: 5, going: true, ok: false, since: "2026-12-03T13:05:00Z" });
    runs = [run(5, "Daily fetch SG_test test", "completed", "success")];
    expect(await runOf(["SG_test"], "SG_test", 5)).toMatchObject({ id: 5, going: false, ok: true });
    runs = [run(5, "Daily fetch SG_test test", "completed", "failure")];
    expect(await runOf(["SG_test"], "SG_test", 5)).toMatchObject({ id: 5, going: false, ok: false });
  });

  it("a run asked by its id that is another profile's is refused", async () => {
    runs = [run(6, "Daily fetch SG test", "in_progress")];
    await expect(runOf(["SG_test"], "SG_test", 6)).rejects.toThrow("6");
  });
});
