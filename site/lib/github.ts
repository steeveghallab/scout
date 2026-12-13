// The runs of GitHub's `daily.yml` (requirements §6.14): started by the Vercel Schedule (app/api/daily) and by the
// jobs page's button, with GITHUB_DISPATCH_TOKEN, which stays on the server (§6.4). A run is named
// "Daily fetch <profile> <database>" (daily.yml run-name). A run into prod runs the code of branch `release`,
// a run into test the code of `main`.
const WORKFLOW = "https://api.github.com/repos/steeveghallab/scout/actions/workflows/daily.yml";
const RUNS = "https://api.github.com/repos/steeveghallab/scout/actions/runs";

/** A run of daily.yml: `going` until GitHub completes it, then `ok` when it succeeded. */
export type Run = { id: number; going: boolean; ok: boolean; since: string };

type GitHubRun = {
  id: number; display_title: string; status: string | null; conclusion: string | null;
  run_started_at?: string; created_at: string;
};

/** The Vercel settings `names`; an error naming those missing. */
function settings<T extends string>(...names: T[]): Record<T, string> {
  const missing = names.filter((name) => !process.env[name]);
  if (missing.length) throw new Error(`Missing Vercel settings: ${missing.join(", ")}`);
  return Object.fromEntries(names.map((name) => [name, process.env[name]])) as Record<T, string>;
}

async function github(url: string, init: RequestInit = {}): Promise<Response> {
  const { GITHUB_DISPATCH_TOKEN } = settings("GITHUB_DISPATCH_TOKEN");
  const response = await fetch(url, {
    ...init,
    headers: {
      accept: "application/vnd.github+json",
      authorization: `Bearer ${GITHUB_DISPATCH_TOKEN}`,
      "x-github-api-version": "2026-03-10",
    },
  });
  if (!response.ok) throw new Error(`GitHub answered ${response.status}: ${await response.text()}`);
  return response;
}

const runName = (profile: string, database: string) => `Daily fetch ${profile} ${database}`;

const branchOf = (database: string) => (database === "prod" ? "release" : "main");

function toRun(run: GitHubRun): Run {
  return { id: run.id, going: run.status !== "completed", ok: run.conclusion === "success", since: run.run_started_at ?? run.created_at };
}

/** Starts daily.yml on the branch of `database` for `profile` into `database`; the new run's id. */
export async function dispatch(profile: string, database: string): Promise<number> {
  const response = await github(`${WORKFLOW}/dispatches`, {
    method: "POST",
    body: JSON.stringify({ ref: branchOf(database), inputs: { profile, database } }),
  });
  return (await response.json()).workflow_run_id;
}

function allowed(profiles: string[], profile: string) {
  if (!profiles.includes(profile)) throw new Error(`Profile ${profile}: not allowed.`);
}

/** The newest run of `profile` into the settings' database (DAILY_DATABASE), on its branch, or the run `id` when given;
 * none when the profile has no run among the last 100. `profiles`: those of the signed-in login. */
export async function runOf(profiles: string[], profile: string, id?: number): Promise<Run | null> {
  allowed(profiles, profile);
  const { DAILY_DATABASE } = settings("DAILY_DATABASE");
  const name = runName(profile, DAILY_DATABASE);
  if (id !== undefined) {
    const run: GitHubRun = await (await github(`${RUNS}/${id}`)).json();
    if (run.display_title !== name) throw new Error(`Run ${id} is not a run of ${profile}.`);
    return toRun(run);
  }
  const { workflow_runs }: { workflow_runs: GitHubRun[] } = await (await github(`${WORKFLOW}/runs?branch=${branchOf(DAILY_DATABASE)}&per_page=100`)).json();
  const run = workflow_runs.find((r) => r.display_title === name);
  return run ? toRun(run) : null;
}

/** Starts a run of `profile` into the settings' database; "going" when one is going already. */
export async function startRun(profiles: string[], profile: string): Promise<Run | "going"> {
  if ((await runOf(profiles, profile))?.going) return "going";
  const id = await dispatch(profile, settings("DAILY_DATABASE").DAILY_DATABASE);
  return { id, going: true, ok: false, since: new Date().toISOString() };
}
