import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { getAuth } from "../lib/auth";
import { getJobsDb, jobsFor } from "../lib/jobs";
import { viewerLanguage } from "../lib/profiles";
import { JobsTable } from "./jobs/jobs-table";

/** The signed-in person's jobs; `?old=1` also the jobs not seen for OLD_AFTER_DAYS. */
export default async function Home({ searchParams }: { searchParams: Promise<{ old?: string | string[] }> }) {
  const requestHeaders = await headers();
  const auth = getAuth();
  const session = await auth.api.getSession({ headers: requestHeaders });
  if (!session) redirect("/login");
  const withOld = (await searchParams).old === "1";
  const profile = session.user.profile;
  const jobs = await jobsFor(auth, getJobsDb(), requestHeaders, profile, { withOld });
  return <JobsTable jobs={jobs} profile={profile} lang={viewerLanguage(profile)} withOld={withOld} />;
}
