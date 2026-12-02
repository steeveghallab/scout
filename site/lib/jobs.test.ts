import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { NodeSqliteDialect } from "@better-auth/kysely-adapter/node-sqlite-dialect";
import { Kysely } from "kysely";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { descriptionOf, jobsFor, searchJobs, type JobsDb } from "./jobs";

let dir: string;
let file: DatabaseSync;
let db: Kysely<JobsDb>;

/** The tables of the Turso database: SCHEMA of src/db.py. */
function schema(): string {
  const text = readFileSync(resolve(process.cwd(), "..", "src", "db.py"), "utf8");
  return text.split('SCHEMA = """')[1].split('"""')[0];
}

function addJob(profile: string, title: string, lastSeenAt: string) {
  file.prepare(
    "INSERT INTO jobs (dedup_hash, profile, title, remote, tags, first_seen_at, last_seen_at, date_found, work_modes)"
    + " VALUES (?, ?, ?, 1, '[\"ops\"]', ?, ?, ?, '[\"remote\"]')",
  ).run(`${profile}-${title}`, profile, title, lastSeenAt, lastSeenAt, lastSeenAt.slice(0, 10));
}

beforeAll(() => {
  dir = mkdtempSync(join(tmpdir(), "scout-jobs-"));
  file = new DatabaseSync(join(dir, "scout.db"));
  file.exec(schema());
  db = new Kysely<JobsDb>({ dialect: new NodeSqliteDialect({ database: file }) });
  addJob("colombiana", "newest", "2026-12-01T08:00:00.000000+00:00");
  addJob("colombiana", "13 days", "2026-11-18T08:00:00.000000+00:00");
  addJob("colombiana", "15 days", "2026-11-16T08:00:00.000000+00:00");
  addJob("SG", "his job", "2026-12-01T08:00:00.000000+00:00");
  file.exec("UPDATE jobs SET description = 'Puesto híbrido de NÓMINAS', company_name = 'Acme', has_description = 1,"
    + " work_modes = '[\"remote\", \"onsite\"]' WHERE title = 'newest'");
  file.exec("UPDATE jobs SET description = 'secret kanban' WHERE title = 'his job'");
});

afterAll(() => {
  file.close();
  rmSync(dir, { recursive: true, force: true });
});

// The profiles each login sees (profilesFor): hers, his, the admin's; signed out, none.
const HER = ["colombiana"];
const HIM = ["SG"];
const ADMIN = ["SG", "colombiana"];

describe("jobs", () => {
  it("a person gets only their profile's jobs, with the viewer's columns, last_seen_at and the saved work modes", async () => {
    const jobs = await jobsFor(db, HER, "colombiana");
    expect(jobs.map((j) => j.title)).toEqual(["newest", "13 days"]);
    expect(Object.keys(jobs[0]).sort()).toEqual([
      "apply_url", "company_domain", "company_name", "date_found", "date_posted", "has_description", "id",
      "last_seen_at", "location", "modes", "notes", "posting_language", "profile", "remote", "salary_currency",
      "salary_max", "salary_min", "stage", "tags", "title", "url",
    ]);
    expect(jobs[0]).toMatchObject({
      profile: "colombiana", remote: true, tags: ["ops"], stage: "Saved", has_description: true, modes: ["remote", "onsite"],
    });
    expect(jobs[1]).toMatchObject({ has_description: false, modes: ["remote"] });
  });

  it("a profile outside the login's profiles is refused", async () => {
    await expect(jobsFor(db, HER, "SG")).rejects.toThrow("not allowed");
  });

  it("the admin gets another person's jobs", async () => {
    const jobs = await jobsFor(db, ADMIN, "colombiana");
    expect(jobs.map((j) => j.title)).toEqual(["newest", "13 days"]);
  });

  it("signed out gets nothing", async () => {
    await expect(jobsFor(db, [], "colombiana")).rejects.toThrow("not allowed");
  });

  it("a job last seen 15 days before the profile's newest is left out by default and given when asked", async () => {
    expect((await jobsFor(db, HER, "colombiana", { withOld: true })).map((j) => j.title))
      .toEqual(["newest", "13 days", "15 days"]);
  });

  it("a job's description is given to its profile's login only", async () => {
    const [mine] = await jobsFor(db, HER, "colombiana");
    const [his] = await jobsFor(db, HIM, "SG");
    expect(await descriptionOf(db, HER, mine.id)).toBe("Puesto híbrido de NÓMINAS");
    await expect(descriptionOf(db, HER, his.id)).rejects.toThrow("not allowed");
    await expect(descriptionOf(db, [], mine.id)).rejects.toThrow("not allowed");
  });

  it("a keyword is found in title, description or company, whatever its case, in the profile's jobs only", async () => {
    const ids = async (keyword: string) => (await searchJobs(db, HER, "colombiana", keyword)).length;
    expect(await ids("nóminas")).toBe(1);
    expect(await ids("ACME")).toBe(1);
    expect(await ids("15 DAYS")).toBe(1);
    expect(await ids("kanban")).toBe(0);
    await expect(searchJobs(db, HER, "SG", "kanban")).rejects.toThrow("not allowed");
  });
});
