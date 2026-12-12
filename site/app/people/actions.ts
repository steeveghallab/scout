"use server";
// The people page's calls to the server, as the request's signed-in login: lib/people.ts and Better Auth refuse
// any login other than the admin. Each returns the refusal's message, or "" when done.
import { revalidatePath } from "next/cache";
import { headers } from "next/headers";
import { getAuth } from "../../lib/auth";
import { adminAddsPerson, deletePerson, setPassword } from "../../lib/people";
import { profileNames } from "../../lib/profiles";

async function done(call: () => Promise<unknown>): Promise<string> {
  try {
    await call();
  } catch (error) {
    return error instanceof Error ? error.message : String(error);
  }
  revalidatePath("/people");
  return "";
}

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();

export async function addPersonAction(_: string, form: FormData): Promise<string> {
  const person = {
    email: text(form, "email"), password: text(form, "password"), name: text(form, "name"), profile: text(form, "profile"),
  };
  return done(async () => adminAddsPerson(getAuth(), person, await headers(), profileNames()));
}

export async function setPasswordAction(_: string, form: FormData): Promise<string> {
  return done(async () => setPassword(getAuth(), text(form, "userId"), text(form, "password"), await headers()));
}

export async function deletePersonAction(_: string, form: FormData): Promise<string> {
  return done(async () => deletePerson(getAuth(), text(form, "userId"), await headers()));
}
