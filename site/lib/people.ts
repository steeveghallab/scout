// The people of the site: each has a login and one profile; the admin adds, changes and deletes them.
// `adminHeaders` are the headers of the admin's signed-in request; with none, the call comes from the
// server itself (the first admin).
import type { Auth } from "./auth";

export type Person = { email: string; password: string; name: string; profile: string; admin?: boolean };

export async function addPerson(auth: Auth, person: Person, adminHeaders?: Headers) {
  if (!person.profile) throw new Error(`${person.email} has no profile.`);
  const { user } = await auth.api.createUser({
    body: {
      email: person.email,
      password: person.password,
      name: person.name,
      role: person.admin ? "admin" : "user",
      data: { profile: person.profile },
    },
    headers: adminHeaders,
  });
  return user;
}

export async function setPassword(auth: Auth, userId: string, newPassword: string, adminHeaders: Headers) {
  await auth.api.setUserPassword({ body: { userId, newPassword }, headers: adminHeaders });
}

export async function deletePerson(auth: Auth, userId: string, adminHeaders: Headers) {
  await auth.api.removeUser({ body: { userId }, headers: adminHeaders });
}

/** The profiles the signed-in login of `headers` sees: its own; the admin's, every person's. None when signed out. */
export async function profilesFor(auth: Auth, headers: Headers): Promise<string[]> {
  const session = await auth.api.getSession({ headers });
  if (!session) return [];
  if (session.user.role !== "admin") return [session.user.profile];
  const { users } = await auth.api.listUsers({ query: {}, headers });
  return [...new Set(users.map((u) => (u as unknown as { profile: string }).profile))].sort();
}
