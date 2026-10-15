import { authTables } from "@convex-dev/auth/server";
import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

// The job tables of src/db.py. A SQLite column that can be NULL is an optional field.
// Convex indexes do not refuse duplicates: the writing code keeps the SQLite unique keys unique.
export default defineSchema({
  jobs: defineTable({
    dedup_hash: v.string(),
    profile: v.optional(v.string()),
    source: v.optional(v.string()),
    external_id: v.optional(v.string()),
    title: v.optional(v.string()),
    company_name: v.optional(v.string()),
    company_domain: v.optional(v.string()),
    url: v.optional(v.string()),
    location: v.optional(v.string()),
    remote: v.optional(v.boolean()),
    salary_min: v.optional(v.number()),
    salary_max: v.optional(v.number()),
    salary_currency: v.optional(v.string()),
    posting_language: v.optional(v.string()),
    date_posted: v.optional(v.string()),
    date_found: v.optional(v.string()),
    tags: v.optional(v.string()),
    description: v.optional(v.string()),
    apply_url: v.optional(v.string()),
    contact_email: v.optional(v.string()),
    contact_name: v.optional(v.string()),
    contact_phone: v.optional(v.string()),
    // The STAGES of src/db.py.
    stage: v.union(
      v.literal("Saved"),
      v.literal("Applied"),
      v.literal("Interview"),
      v.literal("Offer"),
      v.literal("Rejected"),
    ),
    stage_updated_at: v.optional(v.string()),
    notes: v.optional(v.string()),
    first_seen_at: v.string(),
    last_seen_at: v.string(),
  }).index("by_dedup_hash", ["dedup_hash"]),

  pipeline_history: defineTable({
    job_id: v.id("jobs"),
    from_stage: v.optional(v.string()),
    to_stage: v.string(),
    changed_at: v.string(),
  }),

  api_quota_usage: defineTable({
    source: v.string(),
    period_type: v.string(),
    period_key: v.string(),
    calls_used: v.number(),
    quota_limit: v.optional(v.number()),
    last_updated: v.string(),
  }).index("by_source_and_period_type_and_period_key", ["source", "period_type", "period_key"]),

  source_runs: defineTable({
    profile: v.string(),
    source: v.string(),
    last_complete_date: v.string(),
    last_updated: v.string(),
  }).index("by_profile_and_source", ["profile", "source"]),

  // The test rotation of run_jobs.py: per source, the day of its last test run with a job, and how many.
  test_rotation: defineTable({
    source: v.string(),
    last_passed: v.string(),
    passes: v.number(),
  }).index("by_source", ["source"]),

  spend_log: defineTable({
    profile: v.string(),
    service: v.string(),
    run_date: v.string(),
    jobs: v.optional(v.number()),
    cost_usd: v.number(),
    cost_kind: v.string(),
    account_month_usd: v.optional(v.number()),
    account_limit_usd: v.optional(v.number()),
    cycle_end: v.optional(v.string()),
    recorded_at: v.string(),
  }),

  // A profile's name is the text jobs.profile holds; its search settings stay in config/profiles.yaml.
  profiles: defineTable({
    name: v.string(),
  }).index("by_name", ["name"]),

  // Convex Auth's tables: users, accounts, sessions.
  ...authTables,

  // A person who logs in: their users row, role and profile.
  people: defineTable({
    userId: v.id("users"),
    role: v.union(v.literal("admin"), v.literal("person")),
    profile: v.id("profiles"),
  }).index("by_userId", ["userId"]),
});
