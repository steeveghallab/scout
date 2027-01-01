import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { NodeSqliteDialect } from "@better-auth/kysely-adapter/node-sqlite-dialect";
import { Kysely } from "kysely";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { lastRuns, type RunsDb } from "./runs";

let dir: string;
let file: DatabaseSync;
let db: Kysely<RunsDb>;

/** The tables of the Turso database: SCHEMA of src/storage/db.py. */
function schema(): string {
  const text = readFileSync(resolve(process.cwd(), "..", "src", "storage", "db.py"), "utf8");
  return text.split('SCHEMA = """')[1].split('"""')[0];
}

function addResult(profile: string, started: string, source: string, status: string, jobs: number, note = "") {
  file.prepare(
    "INSERT INTO run_results (profile, run_started_at, source, status, jobs, note, finished_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
  ).run(profile, started, source, status, jobs, note, started.replace("T08", "T09"));
}

beforeAll(() => {
  dir = mkdtempSync(join(tmpdir(), "scout-runs-"));
  file = new DatabaseSync(join(dir, "scout.db"));
  file.exec(schema());
  db = new Kysely<RunsDb>({ dialect: new NodeSqliteDialect({ database: file }) });
  const day1 = "2026-12-01T08:00:00.000000+00:00";
  const day2 = "2026-12-02T08:00:00.000000+00:00";
  const day3 = "2026-12-03T08:00:00.000000+00:00";
  addResult("SG", day1, "remoteok", "OK", 5);
  addResult("SG", day1, "linkedin", "OK", 9);
  addResult("SG", day2, "remoteok", "ERR", 0, "site answered 500");
  addResult("SG", day3, "glassdoor", "SKIPPED", 0, "no browser");
  addResult("colombiana", day1, "remoteok", "EMPTY", 0);
  addResult("colombiana", day2, "remoteok", "PARTIAL", 3, "page limit reached");
});

afterAll(() => {
  file.close();
  rmSync(dir, { recursive: true, force: true });
});

describe("last runs", () => {
  it("each profile gets each source's newest result, profiles and sources by name", async () => {
    expect(await lastRuns(db, "admin")).toEqual([
      { profile: "SG", results: [
        { source: "glassdoor", status: "SKIPPED", jobs: 0, note: "no browser",
          run_started_at: "2026-12-03T08:00:00.000000+00:00", finished_at: "2026-12-03T09:00:00.000000+00:00" },
        { source: "linkedin", status: "OK", jobs: 9, note: "",
          run_started_at: "2026-12-01T08:00:00.000000+00:00", finished_at: "2026-12-01T09:00:00.000000+00:00" },
        { source: "remoteok", status: "ERR", jobs: 0, note: "site answered 500",
          run_started_at: "2026-12-02T08:00:00.000000+00:00", finished_at: "2026-12-02T09:00:00.000000+00:00" },
      ] },
      { profile: "colombiana", results: [
        { source: "remoteok", status: "PARTIAL", jobs: 3, note: "page limit reached",
          run_started_at: "2026-12-02T08:00:00.000000+00:00", finished_at: "2026-12-02T09:00:00.000000+00:00" },
      ] },
    ]);
  });

  it("a login that is not admin, or signed out, is refused", async () => {
    await expect(lastRuns(db, "user")).rejects.toThrow("admin only");
    await expect(lastRuns(db, null)).rejects.toThrow("admin only");
    await expect(lastRuns(db, undefined)).rejects.toThrow("admin only");
  });
});
