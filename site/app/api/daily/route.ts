// The daily start of the site (requirements §6.14): the Vercel Schedule `daily-fetch` (vercel.json) calls this
// route, which starts GitHub's `daily.yml` for the profile and database of the Vercel settings (§6.16).
const DISPATCH = "https://api.github.com/repos/steeveghallab/scout/actions/workflows/daily.yml/dispatches";
const SETTINGS = ["CRON_SECRET", "GITHUB_DISPATCH_TOKEN", "DAILY_PROFILE", "DAILY_DATABASE"] as const;

export async function POST(request: Request) {
  const missing = SETTINGS.filter((name) => !process.env[name]);
  if (missing.length) {
    return new Response(`Missing Vercel settings: ${missing.join(", ")}`, { status: 500 });
  }
  const { CRON_SECRET, GITHUB_DISPATCH_TOKEN, DAILY_PROFILE, DAILY_DATABASE } = process.env;
  if (request.headers.get("authorization") !== `Bearer ${CRON_SECRET}`) {
    return new Response("Unauthorized", { status: 401 });
  }
  const github = await fetch(DISPATCH, {
    method: "POST",
    headers: {
      accept: "application/vnd.github+json",
      authorization: `Bearer ${GITHUB_DISPATCH_TOKEN}`,
      "x-github-api-version": "2026-03-10",
    },
    body: JSON.stringify({ ref: "main", inputs: { profile: DAILY_PROFILE, database: DAILY_DATABASE } }),
  });
  if (!github.ok) {
    return new Response(`GitHub answered ${github.status}: ${await github.text()}`, { status: 502 });
  }
  return new Response(`Started daily.yml for ${DAILY_PROFILE} ${DAILY_DATABASE}`);
}
