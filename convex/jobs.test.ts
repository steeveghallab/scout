/// <reference types="vite/client" />
import { convexTest } from "convex-test";
import { expect, test } from "vitest";
import { internal } from "./_generated/api";
import schema from "./schema";

const modules = import.meta.glob("./**/*.ts");

// The format of _now() in src/db.py.
const PYTHON_UTC = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+00:00$/;

const OLD = "2026-01-01T00:00:00.000000+00:00";

const job = {
  dedup_hash: "h1",
  profile: "SG_test",
  source: "remotive",
  title: "Product Ops Analyst",
  remote: true,
  salary_min: 50000,
};

test("a new job is inserted as Saved", async () => {
  const t = convexTest(schema, modules);
  const result = await t.mutation(internal.jobs.upsert, { jobs: [job] });
  const row = await t.run((ctx) => ctx.db.query("jobs").unique());
  expect(result).toEqual({ inserted: 1, updated: 0 });
  expect(row).toMatchObject({ ...job, stage: "Saved" });
  expect(row?.first_seen_at).toMatch(PYTHON_UTC);
  expect(row?.stage_updated_at).toBe(row?.first_seen_at);
  expect(row?.last_seen_at).toBe(row?.first_seen_at);
});

test("a known job is refreshed, its stage and notes kept", async () => {
  const t = convexTest(schema, modules);
  await t.run((ctx) =>
    ctx.db.insert("jobs", {
      ...job,
      stage: "Applied",
      stage_updated_at: OLD,
      notes: "call back",
      first_seen_at: OLD,
      last_seen_at: OLD,
    }),
  );
  const { salary_min: _, ...refreshed } = { ...job, title: "Senior Product Ops Analyst" };
  const result = await t.mutation(internal.jobs.upsert, { jobs: [refreshed] });
  const row = await t.run((ctx) => ctx.db.query("jobs").unique());
  expect(result).toEqual({ inserted: 0, updated: 1 });
  expect(row).toMatchObject({
    title: "Senior Product Ops Analyst",
    stage: "Applied",
    stage_updated_at: OLD,
    notes: "call back",
    first_seen_at: OLD,
  });
  expect(row?.salary_min).toBeUndefined();
  expect(row?.last_seen_at).toMatch(PYTHON_UTC);
  expect(row?.last_seen_at).not.toBe(OLD);
});

test("two jobs with the same dedup_hash in one call give one row", async () => {
  const t = convexTest(schema, modules);
  const result = await t.mutation(internal.jobs.upsert, {
    jobs: [job, { ...job, title: "Product Operations Analyst" }],
  });
  const rows = await t.run((ctx) => ctx.db.query("jobs").collect());
  expect(result).toEqual({ inserted: 1, updated: 1 });
  expect(rows).toHaveLength(1);
  expect(rows[0]).toMatchObject({ title: "Product Operations Analyst", stage: "Saved" });
});
