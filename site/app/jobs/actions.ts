"use server";
// The jobs page's calls to the server, on the signed-in login of the request (lib/jobs.ts checks the profile).
import { headers } from "next/headers";
import { getAuth } from "../../lib/auth";
import { descriptionOf, getJobsDb, searchJobs } from "../../lib/jobs";

export async function openDescription(id: number): Promise<string> {
  return descriptionOf(getAuth(), getJobsDb(), await headers(), id);
}

export async function searchKeyword(profile: string, keyword: string): Promise<number[]> {
  return searchJobs(getAuth(), getJobsDb(), await headers(), profile, keyword);
}
