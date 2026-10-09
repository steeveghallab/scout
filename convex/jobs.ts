import { v } from "convex/values";
import { internalMutation } from "./_generated/server";
import schema from "./schema";

// The job fields a fetch sends: the fields the person sets and the seen dates are left out.
const fetchedJob = schema.tables.jobs.validator.omit("stage", "stage_updated_at", "notes", "first_seen_at", "last_seen_at");

// Now in the format of _now() in src/db.py, so new and moved rows sort alike.
function now(): string {
  return new Date().toISOString().replace("Z", "000+00:00");
}

// upsert_job of src/db.py, by dedup_hash: a new job is Saved; a known job gets the sent fields,
// keeps its stage, stage_updated_at, notes and first_seen_at, and gets last_seen_at = now.
export const upsert = internalMutation({
  args: { jobs: v.array(fetchedJob) },
  handler: async (ctx, args) => {
    const at = now();
    let inserted = 0;
    let updated = 0;
    for (const job of args.jobs) {
      const existing = await ctx.db
        .query("jobs")
        .withIndex("by_dedup_hash", (q) => q.eq("dedup_hash", job.dedup_hash))
        .unique();
      if (existing === null) {
        await ctx.db.insert("jobs", { ...job, stage: "Saved", stage_updated_at: at, first_seen_at: at, last_seen_at: at });
        inserted += 1;
      } else {
        await ctx.db.replace("jobs", existing._id, {
          ...job,
          stage: existing.stage,
          stage_updated_at: existing.stage_updated_at,
          notes: existing.notes,
          first_seen_at: existing.first_seen_at,
          last_seen_at: at,
        });
        updated += 1;
      }
    }
    return { inserted, updated };
  },
});
