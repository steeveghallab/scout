/// <reference types="vite/client" />
import { convexTest } from "convex-test";
import { expect, test } from "vitest";
import schema from "./schema";

const modules = import.meta.glob("./**/*.ts");

const NOW = "2026-10-08T00:00:00+00:00";

const job = {
  dedup_hash: "h1",
  profile: "SG_test",
  source: "remotive",
  title: "Product Ops Analyst",
  remote: true,
  salary_min: 50000,
  stage: "Saved" as const,
  first_seen_at: NOW,
  last_seen_at: NOW,
};

test("each job table stores and returns a row; pipeline_history points to jobs", async () => {
  const t = convexTest(schema, modules);
  const rows = await t.run(async (ctx) => {
    const jobId = await ctx.db.insert("jobs", job);
    await ctx.db.insert("pipeline_history", { job_id: jobId, from_stage: "Saved", to_stage: "Applied", changed_at: NOW });
    await ctx.db.insert("api_quota_usage", { source: "adzuna", period_type: "month", period_key: "2026-10", calls_used: 3, last_updated: NOW });
    await ctx.db.insert("source_runs", { profile: "SG_test", source: "remotive", last_complete_date: "2026-10-07", last_updated: NOW });
    await ctx.db.insert("spend_log", { profile: "SG_test", service: "apify", run_date: "2026-10-08", cost_usd: 0.5, cost_kind: "actual", recorded_at: NOW });
    const history = await ctx.db.query("pipeline_history").first();
    return {
      job: await ctx.db
        .query("jobs")
        .withIndex("by_dedup_hash", (q) => q.eq("dedup_hash", "h1"))
        .unique(),
      historyJob: history && (await ctx.db.get(history.job_id)),
      quota: await ctx.db
        .query("api_quota_usage")
        .withIndex("by_source_and_period_type_and_period_key", (q) =>
          q.eq("source", "adzuna").eq("period_type", "month").eq("period_key", "2026-10"),
        )
        .unique(),
      run: await ctx.db
        .query("source_runs")
        .withIndex("by_profile_and_source", (q) => q.eq("profile", "SG_test").eq("source", "remotive"))
        .unique(),
      spend: await ctx.db.query("spend_log").first(),
    };
  });
  expect(rows.job).toMatchObject(job);
  expect(rows.historyJob).toMatchObject({ dedup_hash: "h1" });
  expect(rows.quota).toMatchObject({ calls_used: 3 });
  expect(rows.run).toMatchObject({ last_complete_date: "2026-10-07" });
  expect(rows.spend).toMatchObject({ cost_usd: 0.5 });
});

test("a job with a missing required field is refused", async () => {
  const t = convexTest(schema, modules);
  const { first_seen_at, ...noFirstSeen } = job;
  await expect(t.run((ctx) => ctx.db.insert("jobs", noFirstSeen as typeof job))).rejects.toThrow();
});

test("a job with an unknown stage is refused", async () => {
  const t = convexTest(schema, modules);
  await expect(
    t.run((ctx) => ctx.db.insert("jobs", { ...job, stage: "Hired" as "Saved" })),
  ).rejects.toThrow();
});

test("a profile is stored and found by its name", async () => {
  const t = convexTest(schema, modules);
  const profile = await t.run(async (ctx) => {
    await ctx.db.insert("profiles", { name: "SG_test" });
    return await ctx.db
      .query("profiles")
      .withIndex("by_name", (q) => q.eq("name", "SG_test"))
      .unique();
  });
  expect(profile).toMatchObject({ name: "SG_test" });
});
