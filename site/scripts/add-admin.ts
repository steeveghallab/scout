// Adds the site's one admin to scout-test (--test) or scout (--prod): its login is better_auth.<test|prod>_admin_email,
// _password and _profile of config/secrets.yaml, on turso.<test|prod>_url / _token with better_auth.<test|prod>_secret.
// Run in site/: npx tsx scripts/add-admin.ts --test
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { LibsqlDialect } from "@libsql/kysely-libsql";
import { parse } from "yaml";
import { createAuth } from "../lib/auth";
import { addFirstAdmin } from "../lib/people";

async function main() {
  const target = { "--test": "test", "--prod": "prod" }[process.argv[2]];
  if (!target) throw new Error("Usage: npx tsx scripts/add-admin.ts --test | --prod");

  const secrets = parse(readFileSync(resolve(process.cwd(), "..", "config", "secrets.yaml"), "utf8"));
  const turso = secrets?.turso ?? {};
  const auth = secrets?.better_auth ?? {};
  const site = createAuth(
    { dialect: new LibsqlDialect({ url: turso[`${target}_url`], authToken: turso[`${target}_token`] }), type: "sqlite" },
    auth[`${target}_secret`],
  );
  const admin = await addFirstAdmin(site, {
    email: auth[`${target}_admin_email`], password: auth[`${target}_admin_password`], name: "Admin",
    profile: auth[`${target}_admin_profile`],
  });
  console.log(`Admin ${admin.email} added to ${target}.`);
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
