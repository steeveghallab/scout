// The last-run panel, admin only: each source's newest result of each profile, as run_jobs.py saves it
// (record_run_result of src/storage/db.py). The table is in SCHEMA of src/storage/db.py.
import { LibsqlDialect } from "@libsql/kysely-libsql";
import { Kysely, sql } from "kysely";
import { siteSettings } from "./auth";

type RunResultRow = {
  profile: string; run_started_at: string; source: string; status: string; jobs: number; note: string;
  finished_at: string;
};

export type RunsDb = { run_results: RunResultRow };

export type RunResult = Omit<RunResultRow, "profile">;

export type ProfileRuns = { profile: string; results: RunResult[] };

let db: Kysely<RunsDb> | undefined;

/** The site's database, with the keys of `siteSettings`. */
export function getRunsDb(): Kysely<RunsDb> {
  if (!db) {
    const { url, authToken } = siteSettings();
    db = new Kysely<RunsDb>({ dialect: new LibsqlDialect({ url, authToken }) });
  }
  return db;
}

/** Each profile's newest result of each source, profiles and sources by name, when `role` (the signed-in login's)
 * is admin; else refused. */
export async function lastRuns(database: Kysely<RunsDb>, role: string | null | undefined): Promise<ProfileRuns[]> {
  if (role !== "admin") throw new Error("The last-run panel is admin only.");
  const { rows } = await sql<RunResultRow>`
    SELECT profile, source, status, jobs, note, run_started_at, finished_at FROM (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY profile, source ORDER BY finished_at DESC) AS newest
      FROM run_results)
    WHERE newest = 1 ORDER BY profile, source`.execute(database);
  const runs: ProfileRuns[] = [];
  for (const { profile, ...result } of rows) {
    if (runs.at(-1)?.profile !== profile) runs.push({ profile, results: [] });
    runs.at(-1)!.results.push(result);
  }
  return runs;
}
