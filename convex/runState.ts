import { v } from "convex/values";
import { internalMutation, internalQuery } from "./_generated/server";
import schema from "./schema";

// The spend fields a fetch sends: recorded_at is set here.
const spend = schema.tables.spend_log.validator.omit("recorded_at");

// Now in the format of _now() in src/db.py, so new and moved rows sort alike.
function now(): string {
  return new Date().toISOString().replace("Z", "000+00:00");
}

// get_last_complete_date of src/db.py: the day of the last complete fetch of the source for the profile.
export const getLastCompleteDate = internalQuery({
  args: { profile: v.string(), source: v.string() },
  handler: async (ctx, args) => {
    const row = await ctx.db
      .query("source_runs")
      .withIndex("by_profile_and_source", (q) => q.eq("profile", args.profile).eq("source", args.source))
      .unique();
    return row === null ? null : row.last_complete_date;
  },
});

// set_last_complete_date of src/db.py: creates or replaces the profile and source row.
export const setLastCompleteDate = internalMutation({
  args: { profile: v.string(), source: v.string(), day: v.string() },
  handler: async (ctx, args) => {
    const row = await ctx.db
      .query("source_runs")
      .withIndex("by_profile_and_source", (q) => q.eq("profile", args.profile).eq("source", args.source))
      .unique();
    const fields = { last_complete_date: args.day, last_updated: now() };
    if (row === null) {
      await ctx.db.insert("source_runs", { profile: args.profile, source: args.source, ...fields });
    } else {
      await ctx.db.patch("source_runs", row._id, fields);
    }
    return null;
  },
});

// record_api_call of src/db.py: adds the calls to the source and period row, creates it when missing,
// keeps the old quota_limit when none is given.
export const recordApiCall = internalMutation({
  args: {
    source: v.string(),
    period_type: v.string(),
    period_key: v.string(),
    calls: v.number(),
    quota_limit: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const row = await ctx.db
      .query("api_quota_usage")
      .withIndex("by_source_and_period_type_and_period_key", (q) =>
        q.eq("source", args.source).eq("period_type", args.period_type).eq("period_key", args.period_key),
      )
      .unique();
    if (row === null) {
      await ctx.db.insert("api_quota_usage", {
        source: args.source,
        period_type: args.period_type,
        period_key: args.period_key,
        calls_used: args.calls,
        quota_limit: args.quota_limit,
        last_updated: now(),
      });
    } else {
      await ctx.db.patch("api_quota_usage", row._id, {
        calls_used: row.calls_used + args.calls,
        quota_limit: args.quota_limit ?? row.quota_limit,
        last_updated: now(),
      });
    }
    return null;
  },
});

// record_spend of src/db.py: one paid call, one row.
export const recordSpend = internalMutation({
  args: spend.fields,
  handler: async (ctx, args) => {
    await ctx.db.insert("spend_log", { ...args, recorded_at: now() });
    return null;
  },
});

// The test rotation of run_jobs.py: every source's last pass and its number of passes, by source.
export const getTestPasses = internalQuery({
  args: {},
  handler: async (ctx) => {
    const rows = await ctx.db.query("test_rotation").withIndex("by_source").take(1000);
    return rows.map((row) => ({ source: row.source, last_passed: row.last_passed, passes: row.passes }));
  },
});

// One test run of the source returned a job: its day of last pass, and one pass more.
export const recordTestPass = internalMutation({
  args: { source: v.string(), day: v.string() },
  handler: async (ctx, args) => {
    const row = await ctx.db
      .query("test_rotation")
      .withIndex("by_source", (q) => q.eq("source", args.source))
      .unique();
    if (row === null) {
      await ctx.db.insert("test_rotation", { source: args.source, last_passed: args.day, passes: 1 });
    } else {
      await ctx.db.patch("test_rotation", row._id, { last_passed: args.day, passes: row.passes + 1 });
    }
    return null;
  },
});
