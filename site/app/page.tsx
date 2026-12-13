import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { getAuth } from "../lib/auth";
import { getJobsDb, jobsFor } from "../lib/jobs";
import { profilesFor } from "../lib/people";
import { profileSearch, viewerLanguage } from "../lib/profiles";
import { JobsTable } from "./jobs/jobs-table";

/** The signed-in person's jobs, or those of `?profile=` when profilesFor gives it (the admin), else the
 * person's own (`/`); `?old=1` also the
 * jobs not seen for OLD_AFTER_DAYS. The profile's search is read once the profile is allowed. */
export default async function Home({ searchParams }: {
  searchParams: Promise<{ old?: string | string[]; profile?: string | string[] }>;
}) {
  const requestHeaders = await headers();
  const auth = getAuth();
  const session = await auth.api.getSession({ headers: requestHeaders });
  if (!session) redirect("/login");
  const params = await searchParams;
  const withOld = params.old === "1";
  const profile = typeof params.profile === "string" ? params.profile : session.user.profile;
  const profiles = await profilesFor(auth, requestHeaders, session);
  if (!profiles.includes(profile)) redirect(withOld ? "/?old=1" : "/");
  const db = getJobsDb();
  const [jobs, search] = await Promise.all([jobsFor(db, profiles, profile, { withOld }), profileSearch(db, profile)]);
  return <JobsTable jobs={jobs} profile={profile} profiles={profiles} lang={viewerLanguage(profile)} withOld={withOld}
    profileSearch={search} />;
}
