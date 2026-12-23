// Vercel's Ignored Build Step of project scout-5zgm (ignoreCommand of site/vercel.json), run in site/ before the
// build: prints Vercel's Functions Storage and Deployment Storage of vercel.team on their last day
// (config/settings.yaml), against vercel.storage_limit_gb; exit 0 (build skipped) when one is at or above
// vercel.storage_skip_gb; exit 1 (build runs) when both are under it, or a request is refused or fails.
// The token is the project's Environment Variable VERCEL_STORAGE_TOKEN. Plain Node, no package: the check runs
// before the install. Run in site/: node scripts/ignore-build.mts
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const VERCEL_USAGE = "https://api.vercel.com/v1/usage-metrics/query"; // the query `vercel usage` sends (not in the REST API docs)
const STORAGE = { "Functions Storage": "deployment_lambda_storage_size", "Deployment Storage": "deployment_storage_size" };

// The vercel: block of config/settings.yaml, read line by line (the yaml package is not installed yet).
function vercelSettings(settingsText: string): Record<string, string> {
  const block = settingsText.split(/^vercel:\s*$/m)[1]?.split(/^\S/m)[0] ?? "";
  return Object.fromEntries([...block.matchAll(/^\s+(\w+):\s*([^\s#]+)/gm)].map((m) => [m[1], m[2]]));
}

export async function decide(settingsText: string, token: string | undefined, fetchFn: typeof fetch = fetch,
                             now = new Date()): Promise<{ code: 0 | 1; lines: string[] }> {
  if (!token) return { code: 1, lines: ["Vercel storage not read: the project has no VERCEL_STORAGE_TOKEN."] };
  const vercel = vercelSettings(settingsText);
  const limit = Number(vercel.storage_limit_gb), skip = Number(vercel.storage_skip_gb);
  const lines: string[] = [];
  let over = false;
  for (const [name, metric] of Object.entries(STORAGE)) {
    let said = "";
    try {
      const response = await fetchFn(`${VERCEL_USAGE}?slug=${encodeURIComponent(vercel.team)}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ metric, from: new Date(now.getTime() - 86_400_000).toISOString(), to: now.toISOString(),
                               format: "timeseries", granularity: { unit: "day", step: 1 },
                               views: { total: { groupBy: [] } } }),
        signal: AbortSignal.timeout(Number(vercel.request_timeout_seconds) * 1000),
      });
      const text = await response.text();
      said = `${response.status} ${text}`;
      if (!response.ok) throw new Error(said);
      const results = JSON.parse(text).results.views.total.results;
      // A metric with no usage in the range has no result.
      const used = results.length ? results[0].values.at(-1) / 1e9 : 0;
      if (!Number.isFinite(used)) throw new Error(said);
      over ||= used >= skip;
      lines.push(`${name}: ${used.toFixed(2)} GB of ${limit} GB`
                 + (used >= skip ? `, at or above vercel.storage_skip_gb (${skip} GB)` : ""));
    } catch (error) {
      lines.push(`${name}: not read, Vercel answered ${said || (error as Error).message}`);
    }
  }
  if (over) lines.push(`Build skipped: a Vercel storage is at or above vercel.storage_skip_gb (${skip} GB).`);
  return { code: over ? 0 : 1, lines };
}

async function main() {
  let result: { code: 0 | 1; lines: string[] };
  try {
    const settings = readFileSync(resolve(process.cwd(), "..", "config", "settings.yaml"), "utf8");
    result = await decide(settings, process.env.VERCEL_STORAGE_TOKEN);
  } catch (error) {
    result = { code: 1, lines: [`Vercel storage not read: ${(error as Error).message}`] };
  }
  for (const line of result.lines) console.log(line);
  process.exitCode = result.code;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
