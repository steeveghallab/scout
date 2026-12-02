import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { getMigrations } from "better-auth/db/migration";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { createAuth, type Auth } from "./auth";
import { addFirstAdmin, addPerson, profilesFor } from "./people";

let dir: string;
let auth: Auth;
let file: DatabaseSync;

beforeAll(async () => {
  dir = mkdtempSync(join(tmpdir(), "scout-people-"));
  file = new DatabaseSync(join(dir, "auth.db"));
  auth = createAuth(file, "test-secret-".repeat(4));
  await (await getMigrations(auth.options)).runMigrations();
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
    expect(await profilesFor(auth, await signIn("admin@test.local", "admin-pass-1"))).toEqual(["SG", "colombiana"]);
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
});
