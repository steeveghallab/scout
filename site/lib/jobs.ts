// The jobs of one profile, read on the server: the columns of the jobs page plus `last_seen_at`, and
// the description button and work modes saved with each job (listing_values of src/storage/db.py); each description is
// read on its own, when it is opened; a job's stage is saved with its row of pipeline_history. The tables are in
// SCHEMA of src/storage/db.py.
import { LibsqlDialect } from "@libsql/kysely-libsql";
import { Kysely, sql, type Generated } from "kysely";
import { siteSettings } from "./auth";
import { STAGES } from "./stages";

/** A job not seen for this many days before the profile's newest `last_seen_at` is left out unless asked. */
export const OLD_AFTER_DAYS = 14;

type JobRow = {
  id: number; source: string | null; links: string | null; title: string | null; company_name: string | null; company_domain: string | null;
  url: string | null; location: string | null; remote: number | null; salary_min: number | null;
  salary_max: number | null; salary_currency: string | null; posting_language: string | null;
  date_posted: string | null; date_found: string | null; tags: string | null; description: string | null;
  apply_url: string | null; profile: string; stage: string; stage_updated_at: string | null; notes: string | null;
  last_seen_at: string; has_description: number | null; work_modes: string | null;
};

type HistoryRow = { id: Generated<number>; job_id: number; from_stage: string | null; to_stage: string; changed_at: string };

/** The check of a job, one row per subject (scripts/check_places.py): the columns the site reads. */
type CheckRow = {
  job_id: number; subject: string; result: string | null; town: string | null; km: number | null; words: string | null;
};

/** A profile's saved search: keywords, locations and languages as JSON lists (lib/profiles.ts). */
type ProfileSearchRow = {
  profile: string; keywords: string; locations: string; nearby_km: number | null; languages: string;
  not_found: string | null;
};

export type JobsDb = { jobs: JobRow; pipeline_history: HistoryRow; profile_search: ProfileSearchRow; job_checks: CheckRow };

/** A source's link to a job. */
export type Link = { source: string; url: string };

/** The results of the check of a job's work mode that replace its label (SHOWN_MODES of src/offer/place_check.py). */
const CHECKED_MODES: Record<string, string> = {
  "Remote": "remote", "Hybrid": "hybrid", "On-site": "onsite", "Not clear": "unclear",
};

/** Why a job is too far: the town of its ad, its distance (none when not known) and the ad's words. */
export type TooFar = { town: string | null; km: number | null; words: string | null };

/** A job of the list: no description, but whether it has one, its work modes ("unknown" when none; the checked one when
 * there is one, "unclear" when its ad says both remote and on-site, with the ad's words that say it), each source's link
 * (none for a job saved before links were) and, for a job whose place is marked Too far, why. */
export type Job = Omit<JobRow, "remote" | "tags" | "description" | "has_description" | "work_modes" | "stage_updated_at" | "links"> & {
  remote: boolean; tags: string[]; has_description: boolean; modes: string[]; links: Link[]; too_far: TooFar | null;
  mode_words: string | null;
};

/** `profiles`: the profiles the signed-in login sees (profilesFor of lib/people.ts). */
export function allow(profiles: string[], profile: string) {
  if (!profiles.includes(profile)) throw new Error(`Profile ${profile}: not allowed.`);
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

/** A JSON list (`tags`, `work_modes`, `links`); else none. */
function parseList<T = string>(text: string | null): T[] {
  if (!text) return [];
  try {
    const value = JSON.parse(text);
    return Array.isArray(value) ? value : [];
  } catch {
    return [];
  }
}

/** The jobs of `profile`, newest found first, when it is in `profiles`; else refused.
 * `withOld`: also the jobs not seen for OLD_AFTER_DAYS. `withFar`: also the jobs at stage Saved whose place is marked
 * Too far (job_checks); at another stage they are always given. */
export async function jobsFor(
  database: Kysely<JobsDb>, profiles: string[], profile: string, { withOld = false, withFar = false } = {},
): Promise<Job[]> {
  allow(profiles, profile);
  let query = database.selectFrom("jobs")
    .leftJoin("job_checks as far", (join) => join.onRef("far.job_id", "=", "jobs.id")
      .on("far.subject", "=", "place").on("far.result", "=", "Too far")
      .on((eb) => eb.not(eb.exists(eb.selectFrom("job_checks as home").select("home.job_id")
        .whereRef("home.job_id", "=", "jobs.id").where("home.subject", "=", "work mode").where("home.result", "=", "Remote")))))
    .leftJoin("job_checks as mode", (join) => join.onRef("mode.job_id", "=", "jobs.id")
      .on("mode.subject", "=", "work mode").on("mode.result", "in", Object.keys(CHECKED_MODES)))
    .select([
      "id", "source", "links", "title", "company_name", "company_domain", "url", "location", "remote", "salary_min", "salary_max",
      "salary_currency", "posting_language", "date_posted", "date_found", "tags", "apply_url", "profile",
      "stage", "notes", "last_seen_at", "has_description", "work_modes",
      "far.job_id as far_id", "far.town as far_town", "far.km as far_km", "far.words as far_words",
      "mode.result as checked_mode", "mode.words as mode_words",
    ])
    .where("profile", "=", profile);
  if (!withOld) {
    query = query.where(sql<boolean>`julianday(last_seen_at) >= (
      SELECT julianday(MAX(last_seen_at)) - ${OLD_AFTER_DAYS} FROM jobs WHERE profile = ${profile})`);
  }
  if (!withFar) query = query.where((eb) => eb.or([eb("far.job_id", "is", null), eb("stage", "!=", "Saved")]));
  const rows = await query.orderBy("date_found", "desc").execute();
  return rows.map(({ work_modes, links, far_id, far_town, far_km, far_words, checked_mode, ...r }) => {
    const modes = checked_mode ? [CHECKED_MODES[checked_mode]] : parseList(work_modes);
    return {
      ...r, remote: Boolean(r.remote), tags: parseList(r.tags), has_description: Boolean(r.has_description),
      modes: modes.length ? modes : ["unknown"], links: parseList<Link>(links),
      too_far: far_id === null ? null : { town: far_town, km: far_km, words: far_words },
    };
  });
}

/** The description of job `id`, when its profile is in `profiles`; else refused. */
export async function descriptionOf(database: Kysely<JobsDb>, profiles: string[], id: number): Promise<string> {
  const row = await database.selectFrom("jobs").select(["profile", "description"]).where("id", "=", id)
    .executeTakeFirst();
  allow(profiles, row?.profile ?? "");
  return row?.description ?? "";
}

/** The ids of `profile`'s jobs whose title, description or company holds `keyword`, whatever its case, when
 * `profile` is in `profiles`; else refused. */
export async function searchJobs(
  database: Kysely<JobsDb>, profiles: string[], profile: string, keyword: string,
): Promise<number[]> {
  allow(profiles, profile);
  const kw = keyword.trim().toLowerCase();
  const rows = await database.selectFrom("jobs").select(["id", "title", "description", "company_name"])
    .where("profile", "=", profile).execute();
  return rows
    .filter((r) => `${r.title ?? ""} ${r.description ?? ""} ${r.company_name ?? ""}`.toLowerCase().includes(kw))
    .map((r) => r.id);
}

/** Sets job `id` to `stage` and adds its pipeline_history row, both or neither, when its profile is in `profiles`;
 * else, or for a stage not in STAGES, refused. The time is written as src/storage/db.py writes it. */
export async function setStage(database: Kysely<JobsDb>, profiles: string[], id: number, stage: string): Promise<void> {
  if (!STAGES.includes(stage)) throw new Error(`${stage} is not a stage.`);
  await database.transaction().execute(async (trx) => {
    const row = await trx.selectFrom("jobs").select(["profile", "stage"]).where("id", "=", id).executeTakeFirst();
    allow(profiles, row?.profile ?? "");
    const now = new Date().toISOString().replace("Z", "000+00:00");
    await trx.updateTable("jobs").set({ stage, stage_updated_at: now }).where("id", "=", id).execute();
    await trx.insertInto("pipeline_history")
      .values({ job_id: id, from_stage: row!.stage, to_stage: stage, changed_at: now }).execute();
  });
}
