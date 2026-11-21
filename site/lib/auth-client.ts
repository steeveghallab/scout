// Better Auth in the browser: calls the site's /api/auth/* route, holds no key.
import { createAuthClient } from "better-auth/react";

export const authClient = createAuthClient();
