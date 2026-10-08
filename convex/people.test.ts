/// <reference types="vite/client" />
import { convexTest } from "convex-test";
import { expect, test } from "vitest";
import { api, internal } from "./_generated/api";
import schema from "./schema";

const modules = import.meta.glob("./**/*.ts");

const person = { email: "test@example.com", password: "right-password", role: "person" as const, profile: "SG_test" };

async function withProfile() {
  const t = convexTest(schema, modules);
  await t.run((ctx) => ctx.db.insert("profiles", { name: "SG_test" }));
  return t;
}

test("an added person gets an account and a people row with their role and profile", async () => {
  const t = await withProfile();
  await t.action(internal.people.add, person);
  const rows = await t.run(async (ctx) => {
    const account = await ctx.db.query("authAccounts").unique();
    const row = await ctx.db.query("people").unique();
    return { account, row, profile: row && (await ctx.db.get(row.profile)) };
  });
  expect(rows.account).toMatchObject({ provider: "password", providerAccountId: "test@example.com" });
  expect(rows.account?.secret).not.toBe("right-password");
  expect(rows.row).toMatchObject({ userId: rows.account?.userId, role: "person" });
  expect(rows.profile).toMatchObject({ name: "SG_test" });
});

test("a person with an unknown profile is refused", async () => {
  const t = await withProfile();
  await expect(t.action(internal.people.add, { ...person, profile: "nobody" })).rejects.toThrow();
  expect(await t.run((ctx) => ctx.db.query("authAccounts").collect())).toHaveLength(0);
});

test("a person with an unknown role is refused", async () => {
  const t = await withProfile();
  await expect(t.action(internal.people.add, { ...person, role: "owner" as "person" })).rejects.toThrow();
});

test("sign-up from outside is refused", async () => {
  const t = await withProfile();
  await expect(
    t.action(api.auth.signIn, {
      provider: "password",
      params: { email: "stranger@example.com", password: "a-password", flow: "signUp" },
    }),
  ).rejects.toThrow(/Sign-up is closed/);
  expect(await t.run((ctx) => ctx.db.query("users").collect())).toHaveLength(0);
});
