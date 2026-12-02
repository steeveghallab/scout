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

/** The site's one admin, added by the server itself; refused when a field is empty or an admin exists. */
export async function addFirstAdmin(auth: Auth, person: Omit<Person, "admin">) {
  for (const [field, value] of Object.entries(person)) {
    if (!value) throw new Error(`The admin has no ${field}.`);
  }
  const ctx = await auth.$context;
  if (await ctx.internalAdapter.countTotalUsers([{ field: "role", value: "admin" }])) {
    throw new Error("The database already has an admin.");
  }
  return addPerson(auth, { ...person, admin: true });
}

export async function setPassword(auth: Auth, userId: string, newPassword: string, adminHeaders: Headers) {
  await auth.api.setUserPassword({ body: { userId, newPassword }, headers: adminHeaders });
}

export async function deletePerson(auth: Auth, userId: string, adminHeaders: Headers) {
  await auth.api.removeUser({ body: { userId }, headers: adminHeaders });
}

type Session = Awaited<ReturnType<Auth["api"]["getSession"]>>;

/** The profiles the signed-in login of `headers` sees: its own; the admin's, every person's. None when signed out.
 * `session`: the login's session already read; read here when not given. */
export async function profilesFor(auth: Auth, headers: Headers, session?: Session): Promise<string[]> {
  if (session === undefined) session = await auth.api.getSession({ headers });
  if (!session) return [];
  if (session.user.role !== "admin") return [session.user.profile];
  const { users } = await auth.api.listUsers({ query: {}, headers });
  return [...new Set(users.map((u) => (u as unknown as { profile: string }).profile))].sort();
}
