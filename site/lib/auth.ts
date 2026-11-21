// Better Auth on Turso: email and password, no sign-up, the admin plugin, one `profile` per user.
// Its tables are in SCHEMA of src/db.py, created by scripts/turso_init.py.
import { LibsqlDialect } from "@libsql/kysely-libsql";
import { betterAuth, type BetterAuthOptions, type BetterAuthPlugin } from "better-auth";
import { admin } from "better-auth/plugins";

/** `database`: the site's Turso (`getAuth`), or a local SQLite file in a test. */
export function createAuth(database: BetterAuthOptions["database"], secret: string, plugins: BetterAuthPlugin[] = []) {
  return betterAuth({
    secret,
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

let auth: Auth | undefined;

/** The site's auth, on the database of TURSO_DATABASE_URL / TURSO_AUTH_TOKEN, signed with BETTER_AUTH_SECRET. */
export function getAuth(): Auth {
  if (!auth) {
    const { TURSO_DATABASE_URL: url, TURSO_AUTH_TOKEN: authToken, BETTER_AUTH_SECRET: secret } = process.env;
    if (!url || !secret) throw new Error("TURSO_DATABASE_URL and BETTER_AUTH_SECRET must be set.");
    auth = createAuth({ dialect: new LibsqlDialect({ url, authToken }), type: "sqlite" }, secret);
  }
  return auth;
}
