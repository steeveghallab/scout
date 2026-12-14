import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { getAuth } from "../../lib/auth";
import { profilesFor } from "../../lib/people";
import { getRunsDb, lastRuns } from "../../lib/runs";
import "../jobs/jobs.css";
import "./runs.css";

/** A time of run_results (UTC) as `YYYY-MM-DD HH:MM UTC`. */
function utc(iso: string): string {
  return `${iso.slice(0, 10)} ${iso.slice(11, 16)} UTC`;
}

/** The last-run panel, admin only: each profile's newest result of each source. Any other login goes to the
 * jobs page. */
export default async function Runs() {
  const requestHeaders = await headers();
  const auth = getAuth();
  const session = await auth.api.getSession({ headers: requestHeaders });
  if (!session) redirect("/login");
  if (session.user.role !== "admin") redirect("/");
  const runs = await lastRuns(getRunsDb(), session.user.role);
  const profiles = await profilesFor(auth, requestHeaders, session);
  return (
    <main>
      <div className="header-row">
        <h1>Last run</h1>
        <a className="runs-back" href="/">Jobs</a>
      </div>
      {profiles.map((profile) => {
        const results = runs.find((r) => r.profile === profile)?.results ?? [];
        const last = results.reduce((newest, r) => (r.run_started_at > newest ? r.run_started_at : newest), "");
        return (
          <section key={profile} className="runs-profile">
            <h2>{profile}</h2>
            <div className="count">{last ? `Last run started ${utc(last)}` : "No run yet"}</div>
            {results.length > 0 && (
              <table>
                <thead>
                  <tr><th>Source</th><th>Result</th><th>Jobs</th><th>Note</th><th>Finished</th></tr>
                </thead>
                <tbody>
                  {results.map((r) => (
                    <tr key={r.source}>
                      <td className="job-title">{r.source}</td>
                      <td data-label="Result"><span className={`stage-badge status-${r.status.replace(/ /g, "-")}`}>{r.status}</span></td>
                      <td data-label="Jobs">{r.jobs}</td>
                      <td data-label="Note">{r.note}</td>
                      <td data-label="Finished" className="published">{utc(r.finished_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        );
      })}
    </main>
  );
}
