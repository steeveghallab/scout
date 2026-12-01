import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { NodeSqliteDialect } from "@better-auth/kysely-adapter/node-sqlite-dialect";
import { Kysely } from "kysely";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createAuth, type Auth } from "./auth";
import { descriptionOf, jobsFor, searchJobs, type JobsDb } from "./jobs";
import { addPerson } from "./people";

let dir: string;
let file: DatabaseSync;
let auth: Auth;
let db: Kysely<JobsDb>;

/** The tables of the Turso database: SCHEMA of src/db.py. */
function schema(): string {
  const text = readFileSync(resolve(process.cwd(), "..", "src", "db.py"), "utf8");
  return text.split('SCHEMA = """')[1].split('"""')[0];
}

function addJob(profile: string, title: string, lastSeenAt: string) {
  file.prepare(
    "INSERT INTO jobs (dedup_hash, profile, title, remote, tags, first_seen_at, last_seen_at, date_found)"
    + " VALUES (?, ?, ?, 1, '[\"ops\"]', ?, ?, ?)",
  ).run(`${profile}-${title}`, profile, title, lastSeenAt, lastSeenAt, lastSeenAt.slice(0, 10));
}

async function signIn(email: string, password: string) {
  const res = await auth.api.signInEmail({ body: { email, password }, asResponse: true });
  return new Headers({ cookie: res.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ") });
}

beforeAll(async () => {
  dir = mkdtempSync(join(tmpdir(), "scout-jobs-"));
  file = new DatabaseSync(join(dir, "scout.db"));
  file.exec(schema());
  auth = createAuth(file, "test-secret-".repeat(4));
  db = new Kysely<JobsDb>({ dialect: new NodeSqliteDialect({ database: file }) });

  await addPerson(auth, { email: "her@test.local", password: "her-pass-1", name: "Her", profile: "colombiana" });
  await addPerson(auth, { email: "him@test.local", password: "him-pass-1", name: "Him", profile: "SG" });
  await addPerson(auth, { email: "admin@test.local", password: "admin-pass-1", name: "Admin", profile: "SG", admin: true });
  addJob("colombiana", "newest", "2026-12-01T08:00:00.000000+00:00");
  addJob("colombiana", "13 days", "2026-11-18T08:00:00.000000+00:00");
  addJob("colombiana", "15 days", "2026-11-16T08:00:00.000000+00:00");
  addJob("SG", "his job", "2026-12-01T08:00:00.000000+00:00");
  file.exec("UPDATE jobs SET description = 'Puesto híbrido de NÓMINAS', company_name = 'Acme' WHERE title = 'newest'");
  file.exec("UPDATE jobs SET description = 'secret kanban' WHERE title = 'his job'");
});

afterAll(() => {
  file.close();
  rmSync(dir, { recursive: true, force: true });
});

describe("jobs", () => {
  it("a person gets only their profile's jobs, with the viewer's columns and last_seen_at", async () => {
    const jobs = await jobsFor(auth, db, await signIn("her@test.local", "her-pass-1"), "colombiana");
    expect(jobs.map((j) => j.title)).toEqual(["newest", "13 days"]);
    expect(Object.keys(jobs[0]).sort()).toEqual([
      "apply_url", "company_domain", "company_name", "date_found", "date_posted", "has_description", "id",
      "last_seen_at", "location", "modes", "notes", "posting_language", "profile", "remote", "salary_currency",
      "salary_max", "salary_min", "stage", "tags", "title", "url",
    ]);
    expect(jobs[0]).toMatchObject({
      profile: "colombiana", remote: true, tags: ["ops"], stage: "Saved", has_description: true, modes: ["remote", "hybrid"],
    });
    expect(jobs[1]).toMatchObject({ has_description: false, modes: ["remote"] });
  });

  it("another person's profile is refused", async () => {
    await expect(jobsFor(auth, db, await signIn("her@test.local", "her-pass-1"), "SG")).rejects.toThrow("not allowed");
  });

  it("the admin gets another person's jobs", async () => {
    const jobs = await jobsFor(auth, db, await signIn("admin@test.local", "admin-pass-1"), "colombiana");
    expect(jobs.map((j) => j.title)).toEqual(["newest", "13 days"]);
  });

  it("signed out gets nothing", async () => {
    await expect(jobsFor(auth, db, new Headers(), "colombiana")).rejects.toThrow("not allowed");
  });

  it("a job last seen 15 days before the profile's newest is left out by default and given when asked", async () => {
    const headers = await signIn("her@test.local", "her-pass-1");
    expect((await jobsFor(auth, db, headers, "colombiana", { withOld: true })).map((j) => j.title))
      .toEqual(["newest", "13 days", "15 days"]);
  });

  it("a job's description is given to its profile's login only", async () => {
    const her = await signIn("her@test.local", "her-pass-1");
    const [mine] = await jobsFor(auth, db, her, "colombiana");
    const [his] = await jobsFor(auth, db, await signIn("him@test.local", "him-pass-1"), "SG");
    expect(await descriptionOf(auth, db, her, mine.id)).toBe("Puesto híbrido de NÓMINAS");
    await expect(descriptionOf(auth, db, her, his.id)).rejects.toThrow("not allowed");
    await expect(descriptionOf(auth, db, new Headers(), mine.id)).rejects.toThrow("not allowed");
  });

  it("a keyword is found in title, description or company, whatever its case, in the profile's jobs only", async () => {
    const her = await signIn("her@test.local", "her-pass-1");
    const ids = async (keyword: string) =>
      (await searchJobs(auth, db, her, "colombiana", keyword)).length;
    expect(await ids("nóminas")).toBe(1);
    expect(await ids("ACME")).toBe(1);
    expect(await ids("15 DAYS")).toBe(1);
    expect(await ids("kanban")).toBe(0);
    await expect(searchJobs(auth, db, her, "SG", "kanban")).rejects.toThrow("not allowed");
  });
});
