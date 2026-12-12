// The settings of config/profiles.yaml the site uses. next.config.ts ships the file to Vercel.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { parse } from "yaml";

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

/** What `profile` searches: its keywords, locations, nearby_km and languages. */
export type ProfileSearch = { keywords: string[]; locations: string[]; nearbyKm: number | null; languages: string[] };

/** The search of `profile`; empty lists and no km when it has none or is not in the file. */
export function profileSearch(profile: string, profilesPath = PROFILES): ProfileSearch {
  const p = readProfile(profile, profilesPath);
  const list = (value: unknown) => (Array.isArray(value) ? value.map(String) : []);
  return {
    keywords: list(p.keywords), locations: list(p.locations),
    nearbyKm: typeof p.nearby_km === "number" ? p.nearby_km : null, languages: list(p.languages),
  };
}
