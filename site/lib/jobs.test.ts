import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { NodeSqliteDialect } from "@better-auth/kysely-adapter/node-sqlite-dialect";
import { Kysely } from "kysely";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { descriptionOf, jobsFor, searchJobs, setStage, type JobsDb } from "./jobs";
import { STAGES } from "./stages";

let dir: string;
let file: DatabaseSync;
let db: Kysely<JobsDb>;

/** The tables of the Turso database: SCHEMA of src/storage/db.py. */
function schema(): string {
  const text = readFileSync(resolve(process.cwd(), "..", "src", "storage", "db.py"), "utf8");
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
      "last_seen_at", "links", "location", "mode_words", "modes", "notes", "posting_language", "profile", "remote", "salary_currency",
      "salary_max", "salary_min", "source", "stage", "tags", "title", "too_far", "url",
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

  it("a job marked too far is left out unless asked, and stays when its stage is not Saved", async () => {
    const check = (title: string, subject: string, result: string | null, town: string | null, km: number | null) =>
      file.prepare("INSERT INTO job_checks (job_id, subject, reasons, picked_at, result, town, km, words)"
        + " SELECT id, ?, '[]', '2026-12-01', ?, ?, ?, 'the ad says' FROM jobs WHERE title = ?")
        .run(subject, result, town, km, title);
    const day = "2026-12-01T08:00:00.000000+00:00";
    for (const title of ["far", "far abroad", "far applied", "fine", "not asked", "no check", "far other subject"]) {
      addJob("far_test", title, day);
    }
    addJob("far_test", "far old", "2026-11-01T08:00:00.000000+00:00");
    check("far", "place", "Too far", "Zaragoza", 255.4);
    check("far abroad", "place", "Too far", "Lyon", null);
    check("far applied", "place", "Too far", "Madrid", 504);
    check("far old", "place", "Too far", "Madrid", 504);
    check("fine", "place", "Fine", "Barcelona", 0);
    check("not asked", "place", null, null, null);
    check("far other subject", "other", "Too far", "Madrid", 504);
    file.exec("UPDATE jobs SET stage = 'Applied' WHERE title = 'far applied'");
    const titles = async (asked = {}) =>
      (await jobsFor(db, ["far_test"], "far_test", asked)).map((j) => j.title).sort();
    const listed = ["far applied", "far other subject", "fine", "no check", "not asked"];
    expect(await titles()).toEqual(listed);
    expect(await titles({ withOld: true })).toEqual(listed);
    expect(await titles({ withFar: true })).toEqual([...listed, "far", "far abroad"].sort());
    expect(await titles({ withOld: true, withFar: true })).toEqual([...listed, "far", "far abroad", "far old"].sort());
    const reasons = Object.fromEntries((await jobsFor(db, ["far_test"], "far_test", { withFar: true }))
      .map((j) => [j.title, j.too_far]));
    expect(reasons).toEqual({
      far: { town: "Zaragoza", km: 255.4, words: "the ad says" }, "far abroad": { town: "Lyon", km: null, words: "the ad says" },
      "far applied": { town: "Madrid", km: 504, words: "the ad says" },
      fine: null, "no check": null, "not asked": null, "far other subject": null,
    });
  });

  it("the checked work mode replaces the label, with the ad's words; a job that became remote is listed", async () => {
    const day = "2026-12-01T08:00:00.000000+00:00";
    const results = ["Remote", "Hybrid", "On-site", "Not clear", "Not said", "Unsure", "To ask again", null];
    const check = (title: string, subject: string, result: string | null) =>
      file.prepare("INSERT INTO job_checks (job_id, subject, reasons, picked_at, result, words)"
        + " SELECT id, ?, '[]', '2026-12-01', ?, 'the ad says' FROM jobs WHERE title = ?").run(subject, result, title);
    for (const result of results) {
      addJob("mode_test", `mode ${result}`, day);
      check(`mode ${result}`, "work mode", result);
    }
    file.exec("UPDATE jobs SET work_modes = '[\"unknown\"]' WHERE profile = 'mode_test'");
    addJob("mode_test", "on-site far", day);
    check("on-site far", "work mode", "On-site");
    check("on-site far", "place", "Too far");
    check("mode Remote", "place", "Too far");
    const jobs = await jobsFor(db, ["mode_test"], "mode_test");
    expect(Object.fromEntries(jobs.map((j) => [j.title, [j.modes[0], j.mode_words]]))).toEqual({
      "mode Remote": ["remote", "the ad says"], "mode Hybrid": ["hybrid", "the ad says"], "mode On-site": ["onsite", "the ad says"],
      "mode Not clear": ["unclear", "the ad says"], "mode Not said": ["unknown", null], "mode Unsure": ["unknown", null],
      "mode To ask again": ["unknown", null], "mode null": ["unknown", null],
    });
    expect(jobs.find((j) => j.title === "mode Remote")?.too_far).toBeNull();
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

  it("the stages are those of src/storage/db.py", () => {
    const text = readFileSync(resolve(process.cwd(), "..", "src", "storage", "db.py"), "utf8");
    expect(STAGES).toEqual(JSON.parse(text.split("STAGES = ")[1].split("\n")[0]));
  });

  it("a job's stage is set, with its time, and its history row added", async () => {
    const [mine] = await jobsFor(db, HER, "colombiana");
    await setStage(db, HER, mine.id, "Applied");
    const job = file.prepare("SELECT stage, stage_updated_at FROM jobs WHERE id = ?").get(mine.id) as
      { stage: string; stage_updated_at: string };
    expect(job.stage).toBe("Applied");
    expect(job.stage_updated_at).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}\+00:00$/);
    expect(file.prepare("SELECT from_stage, to_stage, changed_at FROM pipeline_history WHERE job_id = ?").all(mine.id))
      .toEqual([{ from_stage: "Saved", to_stage: "Applied", changed_at: job.stage_updated_at }]);
  });

  it("the admin sets the stage of another person's job", async () => {
    const [, second] = await jobsFor(db, HER, "colombiana");
    await setStage(db, ADMIN, second.id, "Interview");
    expect((await jobsFor(db, HER, "colombiana"))[1].stage).toBe("Interview");
  });

  it("a stage is refused for another profile's job, a missing job and an unknown stage, and nothing is written", async () => {
    const [his] = await jobsFor(db, HIM, "SG");
    const [mine] = await jobsFor(db, HER, "colombiana");
    const history = () => (file.prepare("SELECT COUNT(*) AS n FROM pipeline_history").get() as { n: number }).n;
    const before = history();
    await expect(setStage(db, HER, his.id, "Applied")).rejects.toThrow("not allowed");
    await expect(setStage(db, HER, 999999, "Applied")).rejects.toThrow("not allowed");
    await expect(setStage(db, HER, mine.id, "Hired")).rejects.toThrow("not a stage");
    expect((await jobsFor(db, HIM, "SG"))[0].stage).toBe("Saved");
    expect(history()).toBe(before);
  });
});
