// The jobs of one profile, read on the server: the columns generate_viewer.py reads plus `last_seen_at`; each
// description is read on its own, when it is opened. The jobs table is in SCHEMA of src/db.py.
import { LibsqlDialect } from "@libsql/kysely-libsql";
import { Kysely, sql } from "kysely";
import { siteSettings, type Auth } from "./auth";
import { profilesFor } from "./people";

/** A job not seen for this many days before the profile's newest `last_seen_at` is left out unless asked. */
export const OLD_AFTER_DAYS = 14;

type JobRow = {
  id: number; title: string | null; company_name: string | null; company_domain: string | null;
  url: string | null; location: string | null; remote: number | null; salary_min: number | null;
  salary_max: number | null; salary_currency: string | null; posting_language: string | null;
  date_posted: string | null; date_found: string | null; tags: string | null; description: string | null;
  apply_url: string | null; profile: string; stage: string; notes: string | null; last_seen_at: string;
};

export type JobsDb = { jobs: JobRow };

/** A job of the list: no description, but whether it has one and its work modes, worked out from it. */
export type Job = Omit<JobRow, "remote" | "tags" | "description"> & {
  remote: boolean; tags: string[]; has_description: boolean; modes: string[];
};

// Work mode: "remote" is the source's remote flag; "hybrid" and "on-site" only when the title, location or
// description says so. A job can have several; one with none is "unknown" (the source didn't say).
const HYBRID_RE = /\b(hybrid|hybride|h[ií]brido)\b/i;
const ONSITE_RE = /\b(on-?site|in[- ]office|presencial|sur site|pr[eé]sentiel)\b/i;
function workModes(r: Pick<JobRow, "title" | "location" | "description" | "remote">): string[] {
  const text = `${r.title ?? ""} ${r.location ?? ""} ${r.description ?? ""}`;
  const modes = [];
  if (r.remote) modes.push("remote");
  if (HYBRID_RE.test(text)) modes.push("hybrid");
  if (ONSITE_RE.test(text)) modes.push("onsite");
  return modes.length ? modes : ["unknown"];
}

async function allow(auth: Auth, headers: Headers, profile: string) {
  if (!(await profilesFor(auth, headers)).includes(profile)) throw new Error(`Profile ${profile}: not allowed.`);
}

let db: Kysely<JobsDb> | undefined;

/** The site's database, with the keys of `siteSettings`. */
export function getJobsDb(): Kysely<JobsDb> {
  if (!db) {
    const { url, authToken } = siteSettings();
    db = new Kysely<JobsDb>({ dialect: new LibsqlDialect({ url, authToken }) });
  }
  return db;
}

function parseTags(tags: string | null): string[] {
  if (!tags) return [];
  try {
    const value = JSON.parse(tags);
    return Array.isArray(value) ? value : [];
  } catch {
    return [];
  }
}

/** The jobs of `profile`, newest found first, when `profilesFor` gives it to the login of `headers`; else refused.
 * `withOld`: also the jobs not seen for OLD_AFTER_DAYS. */
export async function jobsFor(
  auth: Auth, database: Kysely<JobsDb>, headers: Headers, profile: string, { withOld = false } = {},
): Promise<Job[]> {
  await allow(auth, headers, profile);
  let query = database.selectFrom("jobs")
    .select([
      "id", "title", "company_name", "company_domain", "url", "location", "remote", "salary_min", "salary_max",
      "salary_currency", "posting_language", "date_posted", "date_found", "tags", "description", "apply_url",
      "profile", "stage", "notes", "last_seen_at",
    ])
    .where("profile", "=", profile);
  if (!withOld) {
    query = query.where(sql<boolean>`julianday(last_seen_at) >= (
      SELECT julianday(MAX(last_seen_at)) - ${OLD_AFTER_DAYS} FROM jobs WHERE profile = ${profile})`);
  }
  const rows = await query.orderBy("date_found", "desc").execute();
  return rows.map(({ description, ...r }) => ({
    ...r, remote: Boolean(r.remote), tags: parseTags(r.tags), has_description: Boolean(description),
    modes: workModes({ ...r, description }),
  }));
}

/** The description of job `id`, when `profilesFor` gives its profile to the login of `headers`; else refused. */
export async function descriptionOf(
  auth: Auth, database: Kysely<JobsDb>, headers: Headers, id: number,
): Promise<string> {
  const row = await database.selectFrom("jobs").select(["profile", "description"]).where("id", "=", id)
    .executeTakeFirst();
  await allow(auth, headers, row?.profile ?? "");
  return row?.description ?? "";
}

/** The ids of `profile`'s jobs whose title, description or company holds `keyword`, whatever its case. */
export async function searchJobs(
  auth: Auth, database: Kysely<JobsDb>, headers: Headers, profile: string, keyword: string,
): Promise<number[]> {
  await allow(auth, headers, profile);
  const kw = keyword.trim().toLowerCase();
  const rows = await database.selectFrom("jobs").select(["id", "title", "description", "company_name"])
    .where("profile", "=", profile).execute();
  return rows
    .filter((r) => `${r.title ?? ""} ${r.description ?? ""} ${r.company_name ?? ""}`.toLowerCase().includes(kw))
    .map((r) => r.id);
}
