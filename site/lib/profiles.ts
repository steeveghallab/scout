// The settings of config/profiles.yaml the site uses. next.config.ts ships the file to Vercel.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { parse } from "yaml";

/** The page texts of app/jobs/texts.ts (VIEWER_LANGUAGES of scripts/generate_viewer.py). */
export const VIEWER_LANGUAGES = ["en", "es"] as const;
export type ViewerLanguage = (typeof VIEWER_LANGUAGES)[number];

const PROFILES = resolve(process.cwd(), "..", "config", "profiles.yaml");

/** The `viewer_language` of `profile`; en when absent, unknown, or the profile is not in the file. */
export function viewerLanguage(profile: string, profilesPath = PROFILES): ViewerLanguage {
  const profiles = parse(readFileSync(/*turbopackIgnore: true*/ profilesPath, "utf8"))?.profiles ?? {};
  const lang = String(profiles[profile]?.viewer_language ?? "en").trim().toLowerCase();
  return (VIEWER_LANGUAGES as readonly string[]).includes(lang) ? (lang as ViewerLanguage) : "en";
}
