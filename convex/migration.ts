import { paginationOptsValidator } from "convex/server";
import { v } from "convex/values";
import { internal } from "./_generated/api";
import { ActionCtx, internalAction, internalQuery } from "./_generated/server";

// Run from the command line with the deploy key: npx convex run migration:counts.
// One query reads at most 16 MiB, so each table is read page by page and the pages are added up.

const NO_PROFILE = "no profile";

const table = v.union(
  v.literal("jobs"),
  v.literal("pipeline_history"),
  v.literal("api_quota_usage"),
  v.literal("source_runs"),
  v.literal("spend_log"),
);

type Table = typeof table.type;

type Page = { counts: Record<string, number>; isDone: boolean; continueCursor: string };

// One page of a table: jobs counted by profile, other rows under the table's name.
export const countPage = internalQuery({
  args: { table, paginationOpts: paginationOptsValidator },
  handler: async (ctx, args): Promise<Page> => {
    const result = await ctx.db.query(args.table).paginate(args.paginationOpts);
    const counts: Record<string, number> = {};
    for (const row of result.page) {
      const key = args.table === "jobs" ? (("profile" in row && row.profile) || NO_PROFILE) : args.table;
      counts[key] = (counts[key] ?? 0) + 1;
    }
    return { counts, isDone: result.isDone, continueCursor: result.continueCursor };
  },
});

async function tally(ctx: ActionCtx, name: Table, pageSize: number): Promise<Record<string, number>> {
  const total: Record<string, number> = {};
  let cursor: string | null = null;
  for (;;) {
    const page: Page = await ctx.runQuery(internal.migration.countPage, {
      table: name,
      paginationOpts: { numItems: pageSize, cursor },
    });
    for (const [key, count] of Object.entries(page.counts)) {
      total[key] = (total[key] ?? 0) + count;
    }
    if (page.isDone) return total;
    cursor = page.continueCursor;
  }
}

// Each profile's job count and the row count of every other moved table.
export const counts = internalAction({
  args: { pageSize: v.optional(v.number()) },
  handler: async (ctx, args) => {
    const pageSize = args.pageSize ?? 1000;
    const rows = async (name: Exclude<Table, "jobs">) => (await tally(ctx, name, pageSize))[name] ?? 0;
    return {
      jobs: await tally(ctx, "jobs", pageSize),
      pipeline_history: await rows("pipeline_history"),
      api_quota_usage: await rows("api_quota_usage"),
      source_runs: await rows("source_runs"),
      spend_log: await rows("spend_log"),
    };
  },
});
