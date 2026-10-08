/// <reference types="vite/client" />
import { convexTest } from "convex-test";
import { expect, test } from "vitest";
import { internal } from "./_generated/api";
import schema from "./schema";

const modules = import.meta.glob("./**/*.ts");

const NOW = "2026-10-08T00:00:00+00:00";

function job(hash: string, profile?: string) {
  return { dedup_hash: hash, profile, stage: "Saved" as const, first_seen_at: NOW, last_seen_at: NOW };
}

test("counts add up across pages: each profile's jobs and each table's rows", async () => {
  const t = convexTest(schema, modules);
  await t.run(async (ctx) => {
    for (const hash of ["a1", "a2", "a3"]) await ctx.db.insert("jobs", job(hash, "A"));
    for (const hash of ["b1", "b2"]) await ctx.db.insert("jobs", job(hash, "B"));
    await ctx.db.insert("source_runs", { profile: "A", source: "remotive", last_complete_date: "2026-10-07", last_updated: NOW });
  });
  const counts = await t.action(internal.migration.counts, { pageSize: 2 });
  expect(counts).toEqual({
    jobs: { A: 3, B: 2 },
    pipeline_history: 0,
    api_quota_usage: 0,
    source_runs: 1,
    spend_log: 0,
  });
});

test("a job with no profile is counted under 'no profile'", async () => {
  const t = convexTest(schema, modules);
  await t.run((ctx) => ctx.db.insert("jobs", job("x1")));
  const counts = await t.action(internal.migration.counts, {});
  expect(counts.jobs).toEqual({ "no profile": 1 });
});
