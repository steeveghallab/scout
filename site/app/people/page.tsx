import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { getAuth } from "../../lib/auth";
import { listPeople } from "../../lib/people";
import { profileNames } from "../../lib/profiles";
import { AddPerson, PersonActions } from "./people-forms";
import "../jobs/jobs.css";
import "./people.css";

/** The people page, admin only: add a person with a profile, change a password, delete a person. Any other login
 * goes to the jobs page. */
export default async function People() {
  const requestHeaders = await headers();
  const auth = getAuth();
  const session = await auth.api.getSession({ headers: requestHeaders });
  if (!session) redirect("/login");
  if (session.user.role !== "admin") redirect("/");
  const people = await listPeople(auth, requestHeaders);
  return (
    <main>
      <div className="header-row">
        <h1>People</h1>
        <a className="people-back" href="/">Jobs</a>
      </div>
      <AddPerson profiles={profileNames()} />
      <table className="people">
        <thead>
          <tr><th>Email</th><th>Name</th><th>Profile</th><th></th></tr>
        </thead>
        <tbody>
          {people.map((p) => (
            <tr key={p.id}>
              <td className="job-title">{p.email} {p.admin && <span className="remote-tag">admin</span>}</td>
              <td data-label="Name">{p.name}</td>
              <td data-label="Profile">{p.profile}</td>
              <td><PersonActions person={p} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  );
}
