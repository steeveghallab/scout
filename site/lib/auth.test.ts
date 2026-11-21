import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { getMigrations } from "better-auth/db/migration";
import { testUtils } from "better-auth/plugins";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createAuth, type Auth } from "./auth";
import { addPerson, profilesFor } from "./people";

let dir: string;
let auth: Auth;
let file: DatabaseSync;

beforeAll(async () => {
  dir = mkdtempSync(join(tmpdir(), "scout-auth-"));
  file = new DatabaseSync(join(dir, "auth.db"));
  auth = createAuth(file, "test-secret-".repeat(4), [testUtils()]);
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

describe("auth", () => {
  it("an added person gets a login and a profile; the admin sees every profile, a person only theirs", async () => {
    await addPerson(auth, { email: "admin@test.local", password: "admin-pass-1", name: "Admin", profile: "SG", admin: true });
    const adminHeaders = await signIn("admin@test.local", "admin-pass-1");
    const person = await addPerson(
      auth, { email: "her@test.local", password: "her-pass-1", name: "Her", profile: "colombiana" }, adminHeaders);
    expect((person as unknown as { profile: string }).profile).toBe("colombiana");

    expect(await profilesFor(auth, await signIn("her@test.local", "her-pass-1"))).toEqual(["colombiana"]);
    expect(await profilesFor(auth, adminHeaders)).toEqual(["SG", "colombiana"]);
  });

  it("a person with no profile is refused", async () => {
    await expect(addPerson(auth, { email: "none@test.local", password: "none-pass-1", name: "None", profile: "" }))
      .rejects.toThrow("no profile");
    const { test } = (await auth.$context) as unknown as { test: { saveUser: (u: object) => Promise<unknown> } };
    await expect(test.saveUser({ id: "u-none", email: "raw@test.local", name: "Raw", emailVerified: false }))
      .rejects.toThrow();
  });

  it("sign-up is refused", async () => {
    await expect(auth.api.signUpEmail({ body: { email: "new@test.local", password: "new-pass-1", name: "New" } }))
      .rejects.toThrow();
  });
});
