// The settings of config/profiles.yaml the site uses, and a profile's search saved in the database, read and saved. next.config.ts ships the file to Vercel.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { Kysely } from "kysely";
import { parse } from "yaml";
import { allow, type JobsDb } from "./jobs";
import { hasCity } from "./search-cities";
import { SEARCH_LANGUAGES } from "./search-languages";

/** The page texts of app/jobs/texts.ts. */
export const VIEWER_LANGUAGES = ["en", "es"] as const;
export type ViewerLanguage = (typeof VIEWER_LANGUAGES)[number];

const PROFILES = resolve(process.cwd(), "..", "config", "profiles.yaml");

function readProfiles(profilesPath: string): Record<string, Record<string, unknown>> {
  return parse(readFileSync(/*turbopackIgnore: true*/ profilesPath, "utf8"))?.profiles ?? {};
}

function readProfile(profile: string, profilesPath: string): Record<string, unknown> {
  return readProfiles(profilesPath)[profile] ?? {};
}

/** The profiles of the file, in its order. */
export function profileNames(profilesPath = PROFILES): string[] {
  return Object.keys(readProfiles(profilesPath));
}

/** The `viewer_language` of `profile`; en when absent, unknown, or the profile is not in the file. */
export function viewerLanguage(profile: string, profilesPath = PROFILES): ViewerLanguage {
  const lang = String(readProfile(profile, profilesPath).viewer_language ?? "en").trim().toLowerCase();
  return (VIEWER_LANGUAGES as readonly string[]).includes(lang) ? (lang as ViewerLanguage) : "en";
}

/** What `profile` searches: its keywords, locations, nearby_km and languages; `notFound`: the locations its last run did
 * not find (run_jobs.py). */
export type ProfileSearch = {
  keywords: string[]; locations: string[]; nearbyKm: number | null; languages: string[]; notFound: string[];
};

/** The search of `profile`: its row of profile_search in `db`, else its search in the file, with no location not found;
 * empty lists and no km when it has none or is not in the file. */
export async function profileSearch(db: Kysely<JobsDb>, profile: string, profilesPath = PROFILES): Promise<ProfileSearch> {
  const row = await db.selectFrom("profile_search").select(["keywords", "locations", "nearby_km", "languages", "not_found"])
    .where("profile", "=", profile).executeTakeFirst();
  const p: Record<string, unknown> = row
    ? { keywords: JSON.parse(row.keywords), locations: JSON.parse(row.locations), nearby_km: row.nearby_km,
      languages: JSON.parse(row.languages), not_found: JSON.parse(row.not_found ?? "[]") }
    : readProfile(profile, profilesPath);
  const list = (value: unknown) => (Array.isArray(value) ? value.map(String) : []);
  return {
    keywords: list(p.keywords), locations: list(p.locations),
    nearbyKm: typeof p.nearby_km === "number" ? p.nearby_km : null, languages: list(p.languages),
    notFound: list(p.not_found),
  };
}

/** Saves `search` as the row of `profile` in profile_search, its lines trimmed, without empty or repeated ones, and
 * no location not found, when
 * `profile` is in `profiles` (profilesFor of lib/people.ts); else refused, as is a search with no keyword, no city
 * (hasCity), no language, a language not in SEARCH_LANGUAGES, or a km that is not a whole number above 0. */
export async function saveProfileSearch(db: Kysely<JobsDb>, profiles: string[], profile: string,
  search: Omit<ProfileSearch, "notFound">): Promise<void> {
  allow(profiles, profile);
  const lines = (values: string[]) => [...new Set(values.map((v) => v.trim()).filter(Boolean))];
  const [keywords, locations, languages] = [lines(search.keywords), lines(search.locations), lines(search.languages)];
  if (!keywords.length) throw new Error("The search has no keyword.");
  if (!hasCity(locations)) throw new Error("The search has no city.");
  if (!languages.length) throw new Error("The search has no language.");
  const unknown = languages.filter((code) => !SEARCH_LANGUAGES.includes(code));
  if (unknown.length) throw new Error(`Unknown languages: ${unknown.join(", ")}.`);
  const km = search.nearbyKm;
  if (km !== null && !(Number.isInteger(km) && km > 0)) throw new Error(`${km} km is not a whole number above 0.`);
  const row = { keywords: JSON.stringify(keywords), locations: JSON.stringify(locations), nearby_km: km,
    languages: JSON.stringify(languages), not_found: null };
  await db.insertInto("profile_search").values({ profile, ...row })
    .onConflict((oc) => oc.column("profile").doUpdateSet(row)).execute();
}
