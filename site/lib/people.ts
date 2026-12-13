// The people of the site: each has a login and one profile; the admin adds, changes and deletes them.
// `adminHeaders` are the headers of the admin's signed-in request; with none, the call comes from the
// server itself (the first admin).
import type { Auth } from "./auth";
import { profileNames } from "./profiles";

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

/** A person added by the signed-in admin of `adminHeaders` (Better Auth refuses any other login); refused when
 * `person.profile` is not one of `profiles` (config/profiles.yaml) or a field is empty. */
export async function adminAddsPerson(auth: Auth, person: Omit<Person, "admin">, adminHeaders: Headers, profiles: string[]) {
  for (const [field, value] of Object.entries(person)) {
    if (!value) throw new Error(`The person has no ${field}.`);
  }
  if (!profiles.includes(person.profile)) throw new Error(`${person.profile} is not a profile of config/profiles.yaml.`);
  return addPerson(auth, person, adminHeaders);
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

/** Better Auth refuses any login other than the admin. */
export async function setPassword(auth: Auth, userId: string, newPassword: string, adminHeaders: Headers) {
  await auth.api.setUserPassword({ body: { userId, newPassword }, headers: adminHeaders });
}

/** Better Auth refuses any login other than the admin, and the admin's own login. */
export async function deletePerson(auth: Auth, userId: string, adminHeaders: Headers) {
  await auth.api.removeUser({ body: { userId }, headers: adminHeaders });
}

export type PersonRow = { id: string; email: string; name: string; profile: string; admin: boolean };

/** Every person, by email, for the signed-in admin of `adminHeaders` (Better Auth refuses any other login). */
export async function listPeople(auth: Auth, adminHeaders: Headers): Promise<PersonRow[]> {
  const { users } = await auth.api.listUsers({ query: { sortBy: "email" }, headers: adminHeaders });
  return users.map((u) => ({
    id: u.id, email: u.email, name: u.name,
    profile: (u as unknown as { profile: string }).profile, admin: u.role === "admin",
  }));
}

type Session = Awaited<ReturnType<Auth["api"]["getSession"]>>;

/** The profiles the signed-in login of `headers` sees: its own; the admin's, every profile of config/profiles.yaml
 * (`profilesPath`) in its order, then every person's profile not in it, by name. None when signed out. `session`: the
 * login's session already read; read here when not given. */
export async function profilesFor(auth: Auth, headers: Headers, session?: Session, profilesPath?: string): Promise<string[]> {
  if (session === undefined) session = await auth.api.getSession({ headers });
  if (!session) return [];
  if (session.user.role !== "admin") return [session.user.profile];
  const inFile = profileNames(profilesPath);
  const { users } = await auth.api.listUsers({ query: {}, headers });
  const people = users.map((u) => (u as unknown as { profile: string }).profile);
  return [...inFile, ...[...new Set(people)].filter((p) => !inFile.includes(p)).sort()];
}
