import { describe, expect, it } from "vitest";
import { decide } from "./ignore-build.mjs";

const SETTINGS = `
vercel:
  team: steevegh                      # comment
  storage_limit_gb: 10
  storage_skip_gb: 8
  request_timeout_seconds: 10
`;

// Vercel's answer to one usage-metrics query: the metric's bytes per day, the last day last.
function answer(bytes: Record<string, number>, status = 200): typeof fetch {
  return (async (_url: string, init: RequestInit) => {
    const metric = JSON.parse(init.body as string).metric;
    if (status !== 200) return new Response('{"error":{"code":"forbidden"}}', { status });
    return Response.json({ results: { views: { total: { results: [{ values: [1, bytes[metric]] }] } } } });
  }) as typeof fetch;
}

describe("decide", () => {
  it("skips the build when one storage is at or above storage_skip_gb", async () => {
    const { code, lines } = await decide(SETTINGS, "token",
      answer({ deployment_lambda_storage_size: 8e9, deployment_storage_size: 0.07e9 }));
    expect(code).toBe(0);
    expect(lines).toEqual([
      "Functions Storage: 8.00 GB of 10 GB, at or above vercel.storage_skip_gb (8 GB)",
      "Deployment Storage: 0.07 GB of 10 GB",
      "Build skipped: a Vercel storage is at or above vercel.storage_skip_gb (8 GB).",
    ]);
  });

  it("builds when both storages are under storage_skip_gb", async () => {
    const { code, lines } = await decide(SETTINGS, "token",
      answer({ deployment_lambda_storage_size: 2.78e9, deployment_storage_size: 0.07e9 }));
    expect(code).toBe(1);
    expect(lines).toEqual(["Functions Storage: 2.78 GB of 10 GB", "Deployment Storage: 0.07 GB of 10 GB"]);
  });

  it("builds when Vercel refuses the request, and prints its answer", async () => {
    const { code, lines } = await decide(SETTINGS, "token", answer({}, 403));
    expect(code).toBe(1);
    expect(lines[0]).toBe('Functions Storage: not read, Vercel answered 403 {"error":{"code":"forbidden"}}');
  });

  it("builds when the project has no VERCEL_STORAGE_TOKEN", async () => {
    const { code, lines } = await decide(SETTINGS, undefined, answer({}));
    expect(code).toBe(1);
    expect(lines).toEqual(["Vercel storage not read: the project has no VERCEL_STORAGE_TOKEN."]);
  });
});
