// Adds one person with `profile` to scout-test (--test) or scout (--prod): its login is
// better_auth.<test|prod>_<profile>_email and _password of config/secrets.yaml, on turso.<test|prod>_url / _token
// with better_auth.<test|prod>_secret.
// Run in site/: npx tsx scripts/add-person.ts --prod prod_release
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { LibsqlDialect } from "@libsql/kysely-libsql";
import { parse } from "yaml";
import { createAuth } from "../lib/auth";
import { addPerson } from "../lib/people";

async function main() {
  const target = { "--test": "test", "--prod": "prod" }[process.argv[2]];
  const profile = process.argv[3];
  if (!target || !profile) throw new Error("Usage: npx tsx scripts/add-person.ts --test | --prod <profile>");

  const root = resolve(process.cwd(), "..", "config");
  const profiles = parse(readFileSync(resolve(root, "profiles.yaml"), "utf8"))?.profiles ?? {};
  if (!(profile in profiles)) throw new Error(`${profile} is not a profile of config/profiles.yaml.`);
  const secrets = parse(readFileSync(resolve(root, "secrets.yaml"), "utf8"));
  const turso = secrets?.turso ?? {};
  const auth = secrets?.better_auth ?? {};
  const email = auth[`${target}_${profile}_email`];
  const password = auth[`${target}_${profile}_password`];
  if (!email || !password) throw new Error(`better_auth.${target}_${profile}_email or _password is empty.`);
  const site = createAuth(
    { dialect: new LibsqlDialect({ url: turso[`${target}_url`], authToken: turso[`${target}_token`] }), type: "sqlite" },
    auth[`${target}_secret`],
  );
  const person = await addPerson(site, { email, password, name: profile, profile });
  console.log(`${person.email} (profile ${profile}) added to ${target}.`);
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
