/// <reference types="vite/client" />
import { convexTest } from "convex-test";
import { expect, test } from "vitest";
import { internal } from "./_generated/api";
import schema from "./schema";

const modules = import.meta.glob("./**/*.ts");

// The format of _now() in src/db.py.
const PYTHON_UTC = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+00:00$/;

test("last complete date: none, set, replaced", async () => {
  const t = convexTest(schema, modules);
  const key = { profile: "SG_test", source: "remotive" };
  expect(await t.query(internal.runState.getLastCompleteDate, key)).toBeNull();
  await t.mutation(internal.runState.setLastCompleteDate, { ...key, day: "2026-10-01" });
  expect(await t.query(internal.runState.getLastCompleteDate, key)).toBe("2026-10-01");
  await t.mutation(internal.runState.setLastCompleteDate, { ...key, day: "2026-10-02" });
  expect(await t.query(internal.runState.getLastCompleteDate, key)).toBe("2026-10-02");
  const rows = await t.run((ctx) => ctx.db.query("source_runs").collect());
  expect(rows).toHaveLength(1);
  expect(rows[0].last_updated).toMatch(PYTHON_UTC);
});

test("api calls add up in one period row", async () => {
  const t = convexTest(schema, modules);
  const period = { source: "adzuna", period_type: "month", period_key: "2026-10" };
  await t.mutation(internal.runState.recordApiCall, { ...period, calls: 3, quota_limit: 250 });
  await t.mutation(internal.runState.recordApiCall, { ...period, calls: 2 });
  const rows = await t.run((ctx) => ctx.db.query("api_quota_usage").collect());
  expect(rows).toHaveLength(1);
  expect(rows[0]).toMatchObject({ ...period, calls_used: 5, quota_limit: 250 });
  expect(rows[0].last_updated).toMatch(PYTHON_UTC);
});

test("a spend adds one row", async () => {
  const t = convexTest(schema, modules);
  const spend = {
    profile: "SG_test",
    service: "apify",
    run_date: "2026-10-09",
    jobs: 40,
    cost_usd: 0.2,
    cost_kind: "measured",
    account_month_usd: 1.5,
    account_limit_usd: 5,
    cycle_end: "2026-10-31",
  };
  await t.mutation(internal.runState.recordSpend, spend);
  const rows = await t.run((ctx) => ctx.db.query("spend_log").collect());
  expect(rows).toHaveLength(1);
  expect(rows[0]).toMatchObject(spend);
  expect(rows[0].recorded_at).toMatch(PYTHON_UTC);
});

test("a test pass sets the date and adds 1 to the count", async () => {
  const t = convexTest(schema, modules);
  await t.mutation(internal.runState.recordTestPass, { source: "remotive", day: "2026-10-14" });
  await t.mutation(internal.runState.recordTestPass, { source: "remotive", day: "2026-10-15" });
  await t.mutation(internal.runState.recordTestPass, { source: "ashby", day: "2026-10-15" });
  const rows = await t.query(internal.runState.getTestPasses, {});
  expect(rows).toEqual([
    { source: "ashby", last_passed: "2026-10-15", passes: 1 },
    { source: "remotive", last_passed: "2026-10-15", passes: 2 },
  ]);
});
