import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { getMigrations } from "better-auth/db/migration";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { createAuth, type Auth } from "./auth";
import { addFirstAdmin, addPerson, adminAddsPerson, deletePerson, listPeople, profilesFor, setPassword } from "./people";

let dir: string;
let auth: Auth;
let file: DatabaseSync;
/** A profiles.yaml whose SG_test has no person. */
let profilesPath: string;
const FILE_PROFILES = ["SG", "colombiana", "colombiana_test", "SG_test"];

beforeAll(async () => {
  dir = mkdtempSync(join(tmpdir(), "scout-people-"));
  file = new DatabaseSync(join(dir, "auth.db"));
  auth = createAuth(file, "test-secret-".repeat(4));
  await (await getMigrations(auth.options)).runMigrations();
  profilesPath = join(dir, "profiles.yaml");
  writeFileSync(profilesPath, ["profiles:", ...FILE_PROFILES.map((p) => `  ${p}: {}`)].join("\n"));
});

afterAll(() => {
  file.close();
  rmSync(dir, { recursive: true, force: true });
});

async function signIn(email: string, password: string) {
  const res = await auth.api.signInEmail({ body: { email, password }, asResponse: true });
  return new Headers({ cookie: res.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ") });
}

describe("first admin", () => {
  it("an empty field is refused", async () => {
    await expect(addFirstAdmin(auth, { email: "", password: "admin-pass-1", name: "Admin", profile: "SG" }))
      .rejects.toThrow("email");
    await expect(addFirstAdmin(auth, { email: "admin@test.local", password: "", name: "Admin", profile: "SG" }))
      .rejects.toThrow("password");
  });

  it("is added, signs in and sees every profile", async () => {
    await addPerson(auth, { email: "her@test.local", password: "her-pass-1", name: "Her", profile: "colombiana" });
    await addFirstAdmin(auth, { email: "admin@test.local", password: "admin-pass-1", name: "Admin", profile: "SG" });
    expect(await profilesFor(auth, await signIn("admin@test.local", "admin-pass-1"), undefined, profilesPath))
      .toEqual(FILE_PROFILES);
  });

  it("a second admin is refused", async () => {
    await expect(addFirstAdmin(auth, { email: "two@test.local", password: "two-pass-1", name: "Two", profile: "SG2" }))
      .rejects.toThrow("already has an admin");
  });
});

describe("profiles", () => {
  it("a session given is not read again", async () => {
    const headers = await signIn("her@test.local", "her-pass-1");
    const session = await auth.api.getSession({ headers });
    const getSession = vi.spyOn(auth.api, "getSession");
    expect(await profilesFor(auth, headers, session)).toEqual(["colombiana"]);
    expect(getSession).not.toHaveBeenCalled();
    getSession.mockRestore();
  });

  it("the admin sees every profile of the file, one no person has included; a person only their own", async () => {
    expect(await profilesFor(auth, await signIn("admin@test.local", "admin-pass-1"), undefined, profilesPath))
      .toContain("SG_test");
    expect(await profilesFor(auth, await signIn("her@test.local", "her-pass-1"), undefined, profilesPath))
      .toEqual(["colombiana"]);
  });

  it("the admin also sees a person's profile that is not in the file, after the file's", async () => {
    const admin = await signIn("admin@test.local", "admin-pass-1");
    const { id } = await addPerson(auth, { email: "gone@test.local", password: "gone-pass-1", name: "Gone", profile: "gone" }, admin);
    expect(await profilesFor(auth, admin, undefined, profilesPath)).toEqual([...FILE_PROFILES, "gone"]);
    await deletePerson(auth, id, admin);
  });
});

describe("people of the admin", () => {
  const profiles = ["SG", "colombiana", "colombiana_test"];
  const newPerson = { email: "new@test.local", password: "new-pass-1", name: "New", profile: "colombiana_test" };

  it("a person added by the admin is listed and sees their profile", async () => {
    const admin = await signIn("admin@test.local", "admin-pass-1");
    await adminAddsPerson(auth, newPerson, admin, profiles);
    expect(await listPeople(auth, admin)).toContainEqual(
      expect.objectContaining({ email: "new@test.local", name: "New", profile: "colombiana_test", admin: false }));
    expect(await profilesFor(auth, await signIn("new@test.local", "new-pass-1"))).toEqual(["colombiana_test"]);
  });

  it("is refused when not admin, signed out, or the profile is not in config/profiles.yaml", async () => {
    const her = await signIn("her@test.local", "her-pass-1");
    const other = { ...newPerson, email: "other@test.local" };
    await expect(adminAddsPerson(auth, other, her, profiles)).rejects.toThrow();
    await expect(adminAddsPerson(auth, other, new Headers(), profiles)).rejects.toThrow();
    await expect(listPeople(auth, her)).rejects.toThrow();
    const admin = await signIn("admin@test.local", "admin-pass-1");
    await expect(adminAddsPerson(auth, { ...other, profile: "nobody" }, admin, profiles)).rejects.toThrow("nobody");
    expect((await listPeople(auth, admin)).map((p) => p.email)).not.toContain("other@test.local");
  });

  it("a password is changed by the admin only", async () => {
    const admin = await signIn("admin@test.local", "admin-pass-1");
    const her = await signIn("her@test.local", "her-pass-1");
    const id = (await listPeople(auth, admin)).find((p) => p.email === "new@test.local")!.id;
    await expect(setPassword(auth, id, "her-sets-1", her)).rejects.toThrow();
    await setPassword(auth, id, "new-pass-2", admin);
    expect(await profilesFor(auth, await signIn("new@test.local", "new-pass-2"))).toEqual(["colombiana_test"]);
  });

  it("a person is deleted by the admin only, their profile staying in the admin's; the admin's own login is refused", async () => {
    const admin = await signIn("admin@test.local", "admin-pass-1");
    const her = await signIn("her@test.local", "her-pass-1");
    const people = await listPeople(auth, admin);
    const id = people.find((p) => p.email === "new@test.local")!.id;
    await expect(deletePerson(auth, id, her)).rejects.toThrow();
    await expect(deletePerson(auth, people.find((p) => p.admin)!.id, admin)).rejects.toThrow();
    await deletePerson(auth, id, admin);
    expect((await listPeople(auth, admin)).map((p) => p.email)).not.toContain("new@test.local");
    expect(await profilesFor(auth, admin, undefined, profilesPath)).toEqual(FILE_PROFILES);
  });
});
