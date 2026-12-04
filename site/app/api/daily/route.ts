// The daily starts of the site (requirements §6.14): the Vercel Schedules `daily-fetch-morning` and `daily-fetch`
// (vercel.json) call this route, which starts GitHub's `daily.yml` for the profile and database of the Vercel settings (§6.16).
import { dispatch } from "../../../lib/github";

const SETTINGS = ["CRON_SECRET", "GITHUB_DISPATCH_TOKEN", "DAILY_PROFILE", "DAILY_DATABASE"] as const;

export async function POST(request: Request) {
  const missing = SETTINGS.filter((name) => !process.env[name]);
  if (missing.length) {
    return new Response(`Missing Vercel settings: ${missing.join(", ")}`, { status: 500 });
  }
  const { CRON_SECRET, DAILY_PROFILE, DAILY_DATABASE } = process.env;
  if (request.headers.get("authorization") !== `Bearer ${CRON_SECRET}`) {
    return new Response("Unauthorized", { status: 401 });
  }
  try {
    await dispatch(DAILY_PROFILE!, DAILY_DATABASE!);
  } catch (error) {
    return new Response((error as Error).message, { status: 502 });
  }
  return new Response(`Started daily.yml for ${DAILY_PROFILE} ${DAILY_DATABASE}`);
}
