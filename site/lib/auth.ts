// Better Auth on Turso: email and password, no sign-up, the admin plugin, one `profile` per user.
// Its tables are in SCHEMA of src/storage/db.py, created by scripts/turso_init.py.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { LibsqlDialect } from "@libsql/kysely-libsql";
import { betterAuth, type BetterAuthOptions, type BetterAuthPlugin } from "better-auth";
import { admin } from "better-auth/plugins";
import { parse } from "yaml";

/** `database`: the site's Turso (`getAuth`), or a local SQLite file in a test. */
export function createAuth(
  database: BetterAuthOptions["database"], secret: string, plugins: BetterAuthPlugin[] = [], baseURL?: string,
) {
  return betterAuth({
    secret,
    baseURL,
    database,
    emailAndPassword: { enabled: true, disableSignUp: true },
    user: {
      additionalFields: {
        profile: { type: "string", required: true, input: false },
      },
    },
    plugins: [admin(), ...plugins],
  });
}

export type Auth = ReturnType<typeof createAuth>;

export type SiteSettings = { url: string; authToken?: string; secret: string; baseURL?: string };

// Read on the laptop only: the turbopackIgnore comments keep it out of the files a build ships.
const SECRETS = resolve(/*turbopackIgnore: true*/ process.cwd(), "..", "config", "secrets.yaml");

/** On Vercel, its Environment Variables (TURSO_DATABASE_URL set). On the laptop, the scout-test keys of
 * config/secrets.yaml, on http://localhost:3000. */
export function siteSettings(env: Record<string, string | undefined> = process.env, secretsPath = SECRETS): SiteSettings {
  if (env.TURSO_DATABASE_URL) {
    const { TURSO_DATABASE_URL: url, TURSO_AUTH_TOKEN: authToken, BETTER_AUTH_SECRET: secret } = env;
    if (!secret) throw new Error("BETTER_AUTH_SECRET must be set.");
    return { url, authToken, secret };
  }
  const secrets = parse(readFileSync(/*turbopackIgnore: true*/ secretsPath, "utf8"));
  const key = (section: string, name: string): string => {
    const value = secrets?.[section]?.[name];
    if (!value) throw new Error(`${section}.${name} is empty: set it in ${secretsPath}.`);
    return value;
  };
  return {
    url: key("turso", "test_url"),
    authToken: key("turso", "test_token"),
    secret: key("better_auth", "test_secret"),
    baseURL: "http://localhost:3000",
  };
}

let auth: Auth | undefined;

/** The site's auth, on the database and secret of `siteSettings`. */
export function getAuth(): Auth {
  if (!auth) {
    const { url, authToken, secret, baseURL } = siteSettings();
    auth = createAuth({ dialect: new LibsqlDialect({ url, authToken }), type: "sqlite" }, secret, [], baseURL);
  }
  return auth;
}
