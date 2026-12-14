"use server";
// The jobs page's calls to the server, on the profiles of the request's signed-in login (lib/jobs.ts and
// lib/github.ts check the profile).
import { headers } from "next/headers";
import { getAuth } from "../../lib/auth";
import * as github from "../../lib/github";
import { descriptionOf, getJobsDb, searchJobs, setStage } from "../../lib/jobs";
import { profilesFor } from "../../lib/people";
import { saveProfileSearch, type ProfileSearch, type ViewerLanguage } from "../../lib/profiles";
import { checkPlace as check, readTowns, type PlaceCheck } from "../../lib/towns";

export async function openDescription(id: number): Promise<string> {
  return descriptionOf(getJobsDb(), await profilesFor(getAuth(), await headers()), id);
}

export async function searchKeyword(profile: string, keyword: string): Promise<number[]> {
  return searchJobs(getJobsDb(), await profilesFor(getAuth(), await headers()), profile, keyword);
}

export async function setJobStage(id: number, stage: string): Promise<void> {
  return setStage(getJobsDb(), await profilesFor(getAuth(), await headers()), id, stage);
}

export async function startRun(profile: string): Promise<github.Run | "going"> {
  return github.startRun(await profilesFor(getAuth(), await headers()), profile);
}

export async function runOf(profile: string, id?: number): Promise<github.Run | null> {
  return github.runOf(await profilesFor(getAuth(), await headers()), profile, id);
}

export async function saveSearch(profile: string, search: Omit<ProfileSearch, "notFound">): Promise<void> {
  return saveProfileSearch(getJobsDb(), await profilesFor(getAuth(), await headers()), profile, search);
}

/** Whether the town list names `place` once, for a signed-in login (lib/towns.ts). */
export async function checkPlace(place: string, lang: ViewerLanguage): Promise<PlaceCheck> {
  if (!(await profilesFor(getAuth(), await headers())).length) throw new Error("not signed in");
  return check(readTowns(), place, lang);
}
